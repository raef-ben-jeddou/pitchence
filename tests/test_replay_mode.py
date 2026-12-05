"""The replay override is per thread (one Streamlit session must not switch another's)."""
import threading

from pitchence import llm


def test_override_is_thread_local(monkeypatch):
    monkeypatch.setenv("PITCHENCE_REPLAY", "0")
    llm.set_replay(True)
    seen = {}
    t = threading.Thread(target=lambda: seen.setdefault("other", llm.replay_mode()))
    t.start()
    t.join()
    assert llm.replay_mode() is True      # this thread: override
    assert seen["other"] is False         # another thread: falls back to the env var
    llm.set_replay(None)
    assert llm.replay_mode() is False


def test_env_var_still_works_without_override(monkeypatch):
    llm.set_replay(None)
    monkeypatch.setenv("PITCHENCE_REPLAY", "1")
    assert llm.replay_mode() is True
