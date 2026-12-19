"""Compare action masks with step outcomes on the bundled mk01 instance."""

import copy
from core.parser import load_benchmark
from core.fjsp_env import FJSPMaskedEnv


def main():
    x = load_benchmark('mk01')
    env = FJSPMaskedEnv(x)
    print(env.action_space)
    ok = bad = 0
    for seed in range(10):
        env.reset(seed=seed)
        for step in range(50):
            mask = env.get_valid_action_mask()
            for a, allowed in enumerate(mask):
                # Isolate mutable episode state while sharing the read-only instance.
                test = copy.copy(env)
                for k, v in vars(env).items():
                    if k != 'instance' and hasattr(v, 'copy') and (not isinstance(v, type)):
                        setattr(test, k, v.copy())
                test.step(a)
                accepted = len(test.scheduled_ops) == step + 1
                assert allowed == accepted
                if accepted:
                    ok += 1
                else:
                    bad += 1
            assert len(env.scheduled_ops) == step
            # Only the sampled valid action advances the reference trajectory.
            env.step(int(env.get_random_valid_action()))
        assert len(env.scheduled_ops) == 50 and env.done
    # Counts of accepted, rejected and total probes, not policy scores.
    print(ok, bad, ok + bad)


if __name__ == "__main__":
    main()
