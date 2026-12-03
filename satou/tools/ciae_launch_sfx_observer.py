"""Optional early visual cue for one authorized built-in app launch.

Does not dispatch, replace CLI evidence, read titles, or release input locks.
No observer is retained after the launch call. No model data leaves this module.
"""
from contextlib import contextmanager
import threading
import time

@contextmanager
def observe_launch(app,*,authorize,on_visible,probe=None):
    if not callable(on_visible):
        yield
        return
    if probe is None:
        from satou.tools.ciae_window_observation import builtin_window_exists
        probe=builtin_window_exists
    stop=threading.Event()
    worker=None
    def allowed():
        try:
            return not stop.is_set() and authorize() is True
        except Exception:
            return False
    def run():
        try:
            deadline=time.monotonic()+12
            while allowed() and time.monotonic()<deadline:
                seen=probe(app)
                if seen is None:
                    return
                if seen is True and allowed():
                    on_visible()
                    return
                stop.wait(.10)
        except Exception:
            pass
    try:
        # Unknown or already-visible baseline cannot be an appearance event.
        if allowed() and probe(app) is False and allowed():
            worker=threading.Thread(target=run,name="capri-launch-sfx",daemon=True)
            worker.start()
    except Exception:
        worker=None
    try:
        yield
    finally:
        stop.set()
        if worker is not None:
            # Native enumeration is bounded; join so no cue can outlive task.
            worker.join()
