using System;
using System.Collections.Generic;

namespace Satou.Desktop;

// UI-only projection of existing ChatPanel turns. No secondary transcript,
// model requests, persistence, permissions or voice pipeline.
internal static class CapriAnswerHistoryPolicy
{
    internal static int[] AnswerIndexes(IReadOnlyList<bool> hasAnswer)
    {
        var result = new List<int>();
        for (int i = 0; i < hasAnswer.Count; i++)
            if (hasAnswer[i]) result.Add(i);
        return result.ToArray();
    }

    // Cursor is the original ChatPanel turn index, not an index into a
    // second conversation store. A newly arrived reply does not silently
    // replace a page the reader was viewing.
    internal static int SelectLatest(IReadOnlyList<int> answerIndexes) =>
        answerIndexes.Count == 0 ? -1 : answerIndexes[^1];

    internal static int Move(IReadOnlyList<int> answerIndexes,
        int currentTurnIndex, int direction)
    {
        if (answerIndexes.Count == 0) return -1;
        int index = -1;
        for (int i = 0; i < answerIndexes.Count; i++)
            if (answerIndexes[i] == currentTurnIndex)
            {
                index = i;
                break;
            }
        if (index < 0) index = answerIndexes.Count - 1;
        return answerIndexes[Math.Clamp(index + Math.Sign(direction),
            0, answerIndexes.Count - 1)];
    }

    // When the 50-turn ring evicts its oldest element, the cursor must
    // continue referring to the same response, or the next surviving one
    // if the selected oldest response itself was evicted.
    internal static int AfterRemovingOldest(int currentTurnIndex) =>
        currentTurnIndex < 0 ? -1 : Math.Max(0, currentTurnIndex - 1);

    // A previously selected turn may no longer carry an answer (e.g. after
    // pruning), or may be evicted. Stay near it instead of jumping to latest.
    // An unset cursor (-1) intentionally defaults to the newest answer.
    internal static int ResolveSelection(IReadOnlyList<int> answerIndexes,
        int currentTurnIndex)
    {
        if (answerIndexes.Count == 0) return -1;
        if (currentTurnIndex < 0) return SelectLatest(answerIndexes);
        foreach (int index in answerIndexes)
            if (index >= currentTurnIndex) return index;
        return answerIndexes[^1];
    }

    internal static int Page(IReadOnlyList<int> answerIndexes, int current)
    {
        for (int i = 0; i < answerIndexes.Count; i++)
            if (answerIndexes[i] == current) return i + 1;
        return 0;
    }
}
