using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using System.Runtime.CompilerServices;
using HarmonyLib;
using GeyserState = GameStateMachine<Geyser.States, Geyser.StatesInstance, Geyser, object>.State;

namespace CustomizeGeyserPortable
{
    public static class GeyserDormancySchedule
    {
        private static readonly ConditionalWeakTable<Geyser.StatesInstance, WaitingTransition> Waits =
            new ConditionalWeakTable<Geyser.StatesInstance, WaitingTransition>();
        private static readonly Action<object> Complete = CompleteWait;

        public static void Install(Harmony harmony)
        {
            var initialize = AccessTools.DeclaredMethod(typeof(Geyser.States), "InitializeStates",
                new[] { typeof(StateMachine.BaseState).MakeByRefType() });
            var updateModifier = AccessTools.DeclaredMethod(typeof(Geyser), "UpdateModifier", Type.EmptyTypes);
            if (initialize == null || updateModifier == null)
            {
                UnityEngine.Debug.LogWarning("[CustomizeGeyserPortable] Geyser timing repair unavailable: unsupported game methods.");
                return;
            }

            harmony.Patch(initialize, transpiler: new HarmonyMethod(typeof(GeyserDormancySchedule), "ReplaceWaitingTransitions"));
            harmony.Patch(updateModifier, postfix: new HarmonyMethod(typeof(GeyserDormancySchedule), "AfterUpdateModifier"));
        }

        private static IEnumerable<CodeInstruction> ReplaceWaitingTransitions(IEnumerable<CodeInstruction> instructions)
        {
            var code = new List<CodeInstruction>(instructions);
            var states = typeof(Geyser.States);
            var dormant = AccessTools.DeclaredField(states, "dormant");
            var idle = AccessTools.DeclaredField(states, "idle");
            var preErupt = AccessTools.DeclaredField(states, "pre_erupt");
            var native = AccessTools.DeclaredMethod(typeof(GeyserState), "ScheduleGoTo",
                new[] { typeof(Func<Geyser.StatesInstance, float>), typeof(StateMachine.BaseState) });
            var addWait = AccessTools.DeclaredMethod(typeof(GeyserDormancySchedule), "RegisterWait");
            var replacements = new Dictionary<FieldInfo, int>();
            if (dormant == null || idle == null || preErupt == null || native == null || addWait == null)
                return UnsupportedTransitions(code);

            for (int index = 2; index < code.Count; index++)
            {
                if (code[index].opcode != OpCodes.Callvirt || !Equals(code[index].operand, native) ||
                    code[index - 1].opcode != OpCodes.Ldfld || !Equals(code[index - 1].operand, preErupt))
                    continue;

                // The previous Geyser.States field is the receiver of this ScheduleGoTo call.
                for (int sourceIndex = index - 2; sourceIndex >= 0; sourceIndex--)
                {
                    var source = code[sourceIndex].operand as FieldInfo;
                    if (code[sourceIndex].opcode != OpCodes.Ldfld || source == null || source.DeclaringType != states)
                        continue;
                    if (!Equals(source, dormant) && !Equals(source, idle))
                        break;
                    if (replacements.ContainsKey(source))
                        return UnsupportedTransitions(code);
                    replacements.Add(source, index);
                    break;
                }
            }

            if (replacements.Count != 2)
                return UnsupportedTransitions(code);

            foreach (int index in replacements.Values)
            {
                // Preserve the original receiver/arguments and any branch targets.
                code[index].opcode = OpCodes.Call;
                code[index].operand = addWait;
            }
            return code;
        }

        private static IEnumerable<CodeInstruction> UnsupportedTransitions(List<CodeInstruction> code)
        {
            UnityEngine.Debug.LogWarning("[CustomizeGeyserPortable] Geyser timing repair unavailable: unexpected waiting transitions.");
            return code;
        }

        private static GeyserState RegisterWait(GeyserState source, Func<Geyser.StatesInstance, float> remaining, StateMachine.BaseState target)
        {
            source.Enter("Schedule geyser wait", instance =>
            {
                if (!ReferenceEquals(instance.GetCurrentState(), source))
                    return;

                CancelWait(instance, null);
                var wait = new WaitingTransition(source, remaining, target);
                Waits.Add(instance, wait);
                wait.Schedule(instance, false);
            });
            source.Exit("Cancel geyser wait", instance => CancelWait(instance, source));
            return source;
        }

        private static void CancelWait(Geyser.StatesInstance instance, GeyserState source)
        {
            WaitingTransition wait;
            if (!Waits.TryGetValue(instance, out wait) || (source != null && !ReferenceEquals(wait.Source, source)))
                return;

            wait.Handle.ClearScheduler();
            Waits.Remove(instance);
        }

        private static void AfterUpdateModifier(Geyser __instance)
        {
            Geyser.StatesInstance instance = __instance.smi;
            WaitingTransition wait;
            if (instance == null || !Waits.TryGetValue(instance, out wait) ||
                !ReferenceEquals(instance.GetCurrentState(), wait.Source) || !wait.TimingChanged(instance))
                return;

            wait.Handle.ClearScheduler();
            wait.Schedule(instance, true);
        }

        private static void CompleteWait(object context)
        {
            var instance = (Geyser.StatesInstance)context;
            WaitingTransition wait;
            if (!Waits.TryGetValue(instance, out wait) || !ReferenceEquals(instance.GetCurrentState(), wait.Source))
                return;

            // The native scheduler has already dequeued the entry. Do not clear a used handle on Exit.
            wait.Handle = default(SchedulerHandle);
            instance.GoTo(wait.Next);
        }

        private sealed class WaitingTransition
        {
            internal readonly GeyserState Source;
            private readonly Func<Geyser.StatesInstance, float> remaining;
            private readonly StateMachine.BaseState target;
            private float activeLength;
            private float dormantLength;
            private float iterationLength;
            private float eruptionLength;
            internal SchedulerHandle Handle;
            internal StateMachine.BaseState Next;

            internal WaitingTransition(GeyserState source, Func<Geyser.StatesInstance, float> remaining, StateMachine.BaseState target)
            {
                Source = source;
                this.remaining = remaining;
                this.target = target;
            }

            internal bool TimingChanged(Geyser.StatesInstance instance)
            {
                var configuration = instance.master.configuration;
                return activeLength != configuration.GetYearOnDuration() || dormantLength != configuration.GetYearOffDuration() ||
                    (Source == instance.sm.idle && (iterationLength != configuration.GetIterationLength() || eruptionLength != configuration.GetOnDuration()));
            }

            internal void Schedule(Geyser.StatesInstance instance, bool realign)
            {
                Geyser geyser = instance.master;
                var configuration = geyser.configuration;
                activeLength = configuration.GetYearOnDuration();
                dormantLength = configuration.GetYearOffDuration();
                if (Source == instance.sm.idle)
                {
                    iterationLength = configuration.GetIterationLength();
                    eruptionLength = configuration.GetOnDuration();
                }

                float delay = remaining(instance);
                Next = target;
                if (float.IsNaN(delay) || float.IsInfinity(delay) || delay < 0f)
                    return;

                if (Source == instance.sm.dormant && delay == 0f)
                {
                    // A restored or re-timed geyser is already in its active season.
                    // Let native idle arrange the next eruption instead of queueing a missed burst.
                    if (geyser.RemainingActiveTime() <= 0f)
                        return;
                    Next = instance.sm.idle;
                }
                else if (Source == instance.sm.idle)
                {
                    if (realign && geyser.ShouldGoDormant())
                    {
                        delay = 0f;
                        Next = instance.sm.dormant;
                    }
                    else if (delay == 0f && geyser.RemainingEruptPostTime() > 0f)
                    {
                        Next = instance.sm.post_erupt;
                    }
                }

                Handle = instance.Schedule(delay, Complete, instance);
            }
        }
    }
}
