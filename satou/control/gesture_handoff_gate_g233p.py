"""G23.3p: safe handoff input policy for the existing G14/G19 gate.

Only protected Open Palm may pass through during cross-app neutral rearm.
All other hand poses are suppressed until the explicit rearm is complete.
This module never interacts with the OS, camera, microphone or files.
"""


def allow_gate_pose_during_handoff(observed_pose, *, mic_selected=False,
                                   rearm_pending=False):
    if type(observed_pose) is not str or type(mic_selected) is not bool or type(rearm_pending) is not bool:
        return False
    if mic_selected:
        return False
    if rearm_pending:
        return observed_pose == "open_palm"
    return True
