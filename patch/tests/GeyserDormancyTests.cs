using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using CustomizeGeyserPortable;
using HarmonyLib;

namespace UnityEngine
{
    public static class Debug
    {
        public static void LogWarning(object message) { throw new InvalidOperationException(message.ToString()); }
    }
}

public class StateMachine
{
    public class BaseState { }
}

public struct SchedulerHandle
{
    internal Geyser.StatesInstance.Entry Entry;
    public void ClearScheduler()
    {
        if (Entry != null)
            Entry.Action = null;
        Entry = null;
    }
}

public class GameStateMachine<TState, TInstance, TMaster, TDefinition>
{
    public class State : StateMachine.BaseState
    {
        internal readonly List<Action<TInstance>> OnEnter = new List<Action<TInstance>>();
        internal readonly List<Action<TInstance>> OnExit = new List<Action<TInstance>>();

        public State Enter(string name, Action<TInstance> action)
        {
            OnEnter.Add(action);
            return this;
        }

        public State Exit(string name, Action<TInstance> action)
        {
            OnExit.Add(action);
            return this;
        }

        public State ScheduleGoTo(Func<TInstance, float> remaining, StateMachine.BaseState target)
        {
            return Enter("Native wait", instance =>
            {
                var geyser = (Geyser.StatesInstance)(object)instance;
                geyser.Schedule(remaining(instance), _ => geyser.GoTo(target), null);
            });
        }
    }
}

public sealed class Geyser
{
    public sealed class Configuration
    {
        internal float Active = 3600f;
        internal float Dormancy = 2400f;
        internal float Iteration = 720f;
        internal float Eruption = 72f;
        public float GetYearOnDuration() { return Active; }
        public float GetYearOffDuration() { return Dormancy; }
        public float GetIterationLength() { return Iteration; }
        public float GetOnDuration() { return Eruption; }
    }

    public readonly Configuration configuration = new Configuration();
    public readonly StatesInstance smi;
    internal float DormantRemaining;
    internal float IdleRemaining;
    internal float PostRemaining;
    internal float ActiveRemaining;

    public Geyser(States states) { smi = new StatesInstance(states, this); }
    public float RemainingDormantTime() { return DormantRemaining; }
    public float RemainingIdleTime() { return IdleRemaining; }
    public float RemainingEruptPostTime() { return PostRemaining; }
    public float RemainingActiveTime() { return ActiveRemaining; }
    public bool ShouldGoDormant() { return ActiveRemaining <= 0f; }

    public void SetYear(float on, float off, float remainingDormant, float remainingActive)
    {
        configuration.Active = on;
        configuration.Dormancy = off;
        DormantRemaining = remainingDormant;
        ActiveRemaining = remainingActive;
        UpdateModifier();
    }

    public void SetIteration(float cycle, float remainingIdle, float remainingPost)
    {
        configuration.Iteration = cycle;
        IdleRemaining = remainingIdle;
        PostRemaining = remainingPost;
        UpdateModifier();
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private void UpdateModifier() { ModifierUpdates++; }
    public int ModifierUpdates { get; private set; }

    public sealed class States : GameStateMachine<States, StatesInstance, Geyser, object>
    {
        public readonly State dormant = new State();
        public readonly State idle = new State();
        public readonly State pre_erupt = new State();
        public readonly State erupt = new State();
        public readonly State post_erupt = new State();

        [MethodImpl(MethodImplOptions.NoInlining)]
        public void InitializeStates(ref StateMachine.BaseState initial)
        {
            initial = idle;
            dormant.ScheduleGoTo(instance => instance.master.RemainingDormantTime(), pre_erupt);
            idle.Enter("Native seasonal check", instance =>
            {
                if (instance.master.ShouldGoDormant())
                    instance.GoTo(dormant);
            });
            idle.ScheduleGoTo(instance => instance.master.RemainingIdleTime(), pre_erupt);
            pre_erupt.ScheduleGoTo(instance => 3f, erupt);
            post_erupt.ScheduleGoTo(instance => instance.master.RemainingEruptPostTime(), idle);
        }
    }

    public sealed class StatesInstance
    {
        internal sealed class Entry
        {
            internal StateMachine.BaseState Owner;
            internal float At;
            internal Action<object> Action;
            internal object Context;
        }

        public readonly States sm;
        public readonly Geyser master;
        private readonly List<Entry> queue = new List<Entry>();
        private StateMachine.BaseState current;
        private float clock;
        internal int Enqueued { get; private set; }

        internal StatesInstance(States states, Geyser geyser) { sm = states; master = geyser; }
        public StateMachine.BaseState GetCurrentState() { return current; }

        public void GoTo(StateMachine.BaseState state)
        {
            if (current == state)
                return;
            var previous = current as States.State;
            foreach (Entry entry in queue)
                if (entry.Owner == previous)
                    entry.Action = null;
            current = null;
            if (previous != null)
                foreach (var exit in previous.OnExit)
                    exit(this);

            current = state;
            var next = state as States.State;
            // Call later Enter actions even if an earlier action switched state.
            // The game stops those actions. This fixture also exercises our guard.
            if (next != null)
                foreach (var enter in next.OnEnter)
                    enter(this);
        }

        public SchedulerHandle Schedule(float delay, Action<object> action, object context)
        {
            var entry = new Entry { Owner = current, At = clock + delay, Action = action, Context = context };
            queue.Add(entry);
            Enqueued++;
            return new SchedulerHandle { Entry = entry };
        }

        internal int Pending { get { return queue.FindAll(entry => entry.Action != null).Count; } }
        internal float Delay { get { return queue.Find(entry => entry.Action != null).At - clock; } }

        internal void Advance(float seconds)
        {
            clock += seconds;
            var due = queue.FindAll(entry => entry.At <= clock);
            due.Sort((left, right) => left.At.CompareTo(right.At));
            foreach (var entry in due)
            {
                queue.Remove(entry);
                if (entry.Action != null)
                    entry.Action(entry.Context);
            }
        }
    }
}

public static class GeyserDormancyTests
{
    private static void Check(bool condition, string message)
    {
        if (!condition)
            throw new InvalidOperationException(message);
    }

    public static int Main()
    {
        var harmony = new Harmony("CustomizeGeyserPortable.GeyserDormancyTests");
        GeyserDormancySchedule.Install(harmony);
        var states = new Geyser.States();
        StateMachine.BaseState defaultState = null;
        states.InitializeStates(ref defaultState);
        Check(defaultState == states.idle, "Native default state must remain idle.");

        // SK24's saved dormant state is entered before the +20% aggregate tuning is reapplied.
        var loaded = new Geyser(states) { DormantRemaining = 600f, IdleRemaining = 941.434f };
        loaded.smi.GoTo(states.dormant);
        loaded.SetYear(116.457f * 600f, (159.382f - 116.457f) * 600f, 0f, 2000f);
        Check(loaded.smi.GetCurrentState() == states.dormant && loaded.smi.Pending == 1 && loaded.smi.Delay == 0f,
            "Reapplied tuning must replace the stale wake-up with one queued, non-inline transition.");
        loaded.smi.Advance(.2f);
        Check(loaded.smi.GetCurrentState() == states.idle && loaded.smi.Delay > 940f,
            "An overdue dormancy must lead to the native idle countdown without a forced eruption.");
        loaded.smi.Advance(650f);
        Check(loaded.smi.GetCurrentState() == states.idle && loaded.smi.Pending == 1,
            "The canceled original wake-up must never fire.");
        loaded.smi.Advance(300f);
        Check(loaded.smi.GetCurrentState() == states.pre_erupt && loaded.smi.Pending == 1,
            "The next real eruption must enter pre-erupt and retain its native schedule.");

        var dormant = new Geyser(states) { DormantRemaining = 60f };
        dormant.smi.GoTo(states.dormant);
        dormant.SetYear(4800f, 1200f, 180f, 0f);
        Check(dormant.smi.Pending == 1 && dormant.smi.Delay == 180f, "Longer dormancy must postpone and replace the wake-up.");
        dormant.SetYear(4800f, 1200f, 30f, 0f);
        Check(dormant.smi.Pending == 1 && dormant.smi.Delay == 180f, "An unchanged clock configuration must leave its queued deadline alone.");
        dormant.SetYear(4200f, 1800f, 30f, 0f);
        Check(dormant.smi.Pending == 1 && dormant.smi.Delay == 30f, "Shorter dormancy must advance and replace the wake-up.");
        dormant.smi.Advance(30f);
        Check(dormant.smi.GetCurrentState() == states.pre_erupt, "A regular dormancy boundary still wakes through native pre-erupt.");

        var idle = new Geyser(states) { IdleRemaining = 50f, ActiveRemaining = 100f };
        idle.smi.GoTo(states.idle);
        idle.SetIteration(1200f, 90f, 0f);
        Check(idle.smi.Pending == 1 && idle.smi.Delay == 90f, "An idle eruption wait must be rescheduled after iteration timing changes.");
        idle.SetYear(3000f, 3000f, 120f, 0f);
        idle.smi.Advance(.2f);
        Check(idle.smi.GetCurrentState() == states.dormant && idle.smi.Pending == 1 && idle.smi.Delay == 120f,
            "An idle geyser re-timed into dormancy must not enter pre-erupt on its previous delay.");

        var restored = new Geyser(states) { ActiveRemaining = 30f, PostRemaining = 2f };
        restored.smi.GoTo(states.dormant);
        restored.smi.Advance(.2f);
        restored.smi.Advance(.2f);
        Check(restored.smi.GetCurrentState() == states.post_erupt, "A saved dormant state restored in a post-eruption window must not replay that eruption.");

        var redirected = new Geyser(states) { DormantRemaining = 93f };
        redirected.smi.GoTo(defaultState);
        Check(redirected.smi.GetCurrentState() == states.dormant && redirected.smi.Pending == 1 && redirected.smi.Delay == 93f,
            "An obsolete idle Enter callback must leave the newly entered dormant state's wait alone.");
        redirected.smi.GoTo(null);
        Check(redirected.smi.Pending == 0, "Exiting or destroying the state must cancel pending work.");
        redirected.smi.Advance(200f);
        Check(redirected.smi.GetCurrentState() == null, "A detached geyser must not transition after cleanup.");

        loaded.smi.Advance(3f);
        Check(loaded.smi.GetCurrentState() == states.erupt, "Native short eruption states remain connected.");
        loaded.SetYear(3000f, 3000f, 420f, 0f);
        Check(loaded.smi.GetCurrentState() == states.erupt, "A tuning update must not cut short an ongoing eruption.");

        Console.WriteLine("PASS geyser timing Harmony fixture: restored SK24, reschedule both directions, native idle and erupt, no stale wake, reentrant enter and cleanup.");
        return 0;
    }
}
