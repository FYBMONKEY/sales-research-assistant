from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from uuid import UUID

from app.config import PROJECT_ROOT
from app.graph.checkpoint import (
    DEFAULT_CHECKPOINT_PATH,
    new_thread_id,
    open_sqlite_checkpointer,
)
from app.graph.competitor_subgraph import build_competitor_subgraph
from app.graph.runtime import ResearchCallbacks, ResearchRuntime
from app.graph.state import initial_research_state
from app.models.schemas import Source
from app.services.source_service import SourceRepository


class _SentinelService:
    def __init__(self, api_key: str, service_marker: str) -> None:
        self.api_key = api_key
        self.service_marker = service_marker

    def __getattr__(self, name: str) -> object:
        raise AssertionError(f"external service must not be called: {name}")


def _runtime_with_sentinels(
    tmp_path: Path,
    *,
    api_key_marker: str,
    callback_marker: str,
    runtime_marker: str,
    service_marker: str,
) -> tuple[ResearchRuntime, list[str]]:
    callback_events: list[str] = []

    def on_started(key: str, _label: str) -> None:
        assert callback_marker
        callback_events.append(f"start:{key}")

    def on_completed(key: str, _label: str) -> None:
        assert callback_marker
        callback_events.append(f"complete:{key}")

    output_root = tmp_path / runtime_marker / "output"
    debug_dir = tmp_path / runtime_marker / "debug"
    output_root.mkdir(parents=True)
    debug_dir.mkdir(parents=True)
    source_repository = SourceRepository()
    source_repository.runtime_service_marker = service_marker
    service = _SentinelService(api_key_marker, service_marker)
    runtime = ResearchRuntime(
        tavily=service,  # type: ignore[arg-type]
        deepseek=service,  # type: ignore[arg-type]
        competitors=service,  # type: ignore[arg-type]
        playbooks=service,  # type: ignore[arg-type]
        reports=service,  # type: ignore[arg-type]
        sources=source_repository,
        callbacks=ResearchCallbacks(
            on_step_started=on_started,
            on_step_completed=on_completed,
        ),
        cancel_event=threading.Event(),
        output_root=output_root,
        debug_dir=debug_dir,
    )
    return runtime, callback_events


def _serializable_state(company_name: str, state_marker: str) -> dict[str, object]:
    state = initial_research_state(company_name, "Owner")
    state.update(
        sources=[
            Source(
                source_id="S001",
                title=f"{company_name} source",
                url=f"https://example.test/{company_name.lower()}",
                domain="example.test",
                source_type="official",
                query="checkpoint test",
                content=state_marker,
                score=0.8,
                supports=["checkpoint-safe evidence"],
            ).model_dump(mode="json")
        ],
        competitor_selection={"competitors": []},
        report_data={"state_marker": state_marker},
        errors=[f"{company_name}-only"],
    )
    # This is the same JSON-safe representation expected by the strict saver.
    json.dumps(state, ensure_ascii=False)
    return state


def test_default_checkpoint_path_and_new_thread_ids() -> None:
    assert DEFAULT_CHECKPOINT_PATH == PROJECT_ROOT / "data" / "langgraph_checkpoints.sqlite"
    assert DEFAULT_CHECKPOINT_PATH.is_absolute()

    thread_ids = [new_thread_id() for _ in range(32)]
    assert len(set(thread_ids)) == len(thread_ids)
    for thread_id in thread_ids:
        parsed = UUID(thread_id)
        assert parsed.version == 4
        assert str(parsed) == thread_id


def test_sqlite_checkpoint_is_writable_isolated_serializable_and_secret_free(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "checkpoints" / "test.sqlite"
    markers = {
        "api_key": "API_KEY_SENTINEL_5FA90DC2",
        "callback": "CALLBACK_SENTINEL_A893FC74",
        "runtime": "RUNTIME_SENTINEL_654CD0D1",
        "service": "SERVICE_SENTINEL_25D9E6F8",
    }
    thread_a = new_thread_id()
    thread_b = new_thread_id()
    config_a = {"configurable": {"thread_id": thread_a}}
    config_b = {"configurable": {"thread_id": thread_b}}
    state_a = _serializable_state("Alpha", "STATE_ALPHA_ONLY_18D19B25")
    state_b = _serializable_state("Beta", "STATE_BETA_ONLY_74BF1D77")
    runtime_a, callback_events_a = _runtime_with_sentinels(
        tmp_path / "runtime-a",
        api_key_marker=markers["api_key"],
        callback_marker=markers["callback"],
        runtime_marker=markers["runtime"],
        service_marker=markers["service"],
    )
    runtime_b, callback_events_b = _runtime_with_sentinels(
        tmp_path / "runtime-b",
        api_key_marker=markers["api_key"],
        callback_marker=markers["callback"],
        runtime_marker=markers["runtime"],
        service_marker=markers["service"],
    )

    with open_sqlite_checkpointer(database_path) as checkpointer:
        graph = build_competitor_subgraph().compile(checkpointer=checkpointer)
        graph.invoke(state_a, config=config_a, context=runtime_a)
        graph.invoke(state_b, config=config_b, context=runtime_b)

        snapshot_a = graph.get_state(config_a)
        snapshot_b = graph.get_state(config_b)
        assert snapshot_a.values["company_name"] == "Alpha"
        assert snapshot_b.values["company_name"] == "Beta"
        assert snapshot_a.values["errors"] == ["Alpha-only"]
        assert snapshot_b.values["errors"] == ["Beta-only"]
        assert snapshot_a.values["report_data"]["state_marker"] == "STATE_ALPHA_ONLY_18D19B25"
        assert snapshot_b.values["report_data"]["state_marker"] == "STATE_BETA_ONLY_74BF1D77"
        assert snapshot_a.values["sources"][0]["content"] == "STATE_ALPHA_ONLY_18D19B25"
        assert snapshot_b.values["sources"][0]["content"] == "STATE_BETA_ONLY_74BF1D77"
        assert checkpointer.get_tuple(config_a) is not None
        assert checkpointer.get_tuple(config_b) is not None

        serialized_a = json.dumps(snapshot_a.values, ensure_ascii=False)
        serialized_b = json.dumps(snapshot_b.values, ensure_ascii=False)
        for marker in markers.values():
            assert marker not in serialized_a
            assert marker not in serialized_b

    assert callback_events_a == [
        "start:competitor_research",
        "complete:competitor_research",
    ]
    assert callback_events_b == [
        "start:competitor_research",
        "complete:competitor_research",
    ]
    assert database_path.exists()
    assert database_path.stat().st_size > 0

    connection = sqlite3.connect(database_path)
    try:
        checkpoint_rows = connection.execute("SELECT COUNT(*) FROM checkpoints").fetchone()
        stored_threads = {
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT thread_id FROM checkpoints"
            ).fetchall()
        }
    finally:
        connection.close()
    assert checkpoint_rows is not None and checkpoint_rows[0] > 0
    assert {thread_a, thread_b} <= stored_threads

    database_artifacts = [
        path
        for path in (
            database_path,
            Path(f"{database_path}-wal"),
            Path(f"{database_path}-shm"),
        )
        if path.exists()
    ]
    database_bytes = b"".join(path.read_bytes() for path in database_artifacts)
    for marker in markers.values():
        assert marker.encode("utf-8") not in database_bytes


def test_sqlite_checkpoint_supports_concurrent_first_open(tmp_path: Path) -> None:
    database_path = tmp_path / "concurrent" / "first-open.sqlite"
    barrier = threading.Barrier(3)
    failures: list[BaseException] = []

    def open_and_write(thread_name: str) -> None:
        try:
            barrier.wait(timeout=5)
            with open_sqlite_checkpointer(database_path) as checkpointer:
                graph = build_competitor_subgraph().compile(checkpointer=checkpointer)
                runtime, _events = _runtime_with_sentinels(
                    tmp_path / thread_name,
                    api_key_marker=f"fake-{thread_name}",
                    callback_marker=f"callback-{thread_name}",
                    runtime_marker=f"runtime-{thread_name}",
                    service_marker=f"service-{thread_name}",
                )
                graph.invoke(
                    _serializable_state(thread_name, f"state-{thread_name}"),
                    config={"configurable": {"thread_id": new_thread_id()}},
                    context=runtime,
                )
        except BaseException as exc:  # captured for assertion on the main thread
            failures.append(exc)

    threads = [
        threading.Thread(target=open_and_write, args=(f"worker-{index}",))
        for index in range(2)
    ]
    for thread in threads:
        thread.start()
    barrier.wait(timeout=5)
    for thread in threads:
        thread.join(timeout=15)

    assert not failures
    assert all(not thread.is_alive() for thread in threads)
    connection = sqlite3.connect(database_path)
    try:
        assert connection.execute("SELECT COUNT(*) FROM checkpoints").fetchone()[0] > 0
    finally:
        connection.close()
