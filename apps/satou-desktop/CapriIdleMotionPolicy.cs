namespace Satou.Desktop;

// Motion/physics safety is intentionally independent of the voice phase.
// Recording, processing and speaking replace face/lip art; they must never
// freeze a floating idle body's bob/sway or cancel the floating lock.
internal static class CapriIdleMotionPolicy
{
    internal static bool ShouldBobAndSway(bool physicsActive, bool idlePose,
        bool dragging, bool walking, bool falling, bool docking,
        bool teleporting, bool staticMotion) =>
        physicsActive && idlePose && !dragging && !walking && !falling &&
        !docking && !teleporting && !staticMotion;
}
