# Objective classifier corpus

630 labelled objectives for the deterministic classifier behind `plan_work`. Each objective is labelled `single`, `phased`, or `managed-goal`; about half are Traditional Chinese, the rest English or mixed.

```sh
python scripts/score-classifier.py
python scripts/score-classifier.py --runtime path/to/other/workflow_skill_router.pyz
```

## Results

| Set | Objectives | `deterministic-objective-v2` | `deterministic-objective-v3` |
| --- | ---: | ---: | ---: |
| `test/holdout2` | 150 | 44.0% | **82.7%** |
| `test/holdout` | 120 | 48.3% | 88.3% |
| `tuning/dev2` | 240 | 34.6% | 95.4% |
| `tuning/dev` | 120 | 45.8% | 100.0% |

`holdout2` is the number to quote. The rules were frozen in a commit, then scored on it once. `holdout` had been scored once before, at 75.0%, by an earlier draft of v3; only aggregate counts from that scoring were seen, so its second score is slightly optimistic. The tuning scores show how well the rules fit examples they were written against and say nothing about new requests.

Most remaining errors choose a smaller envelope than the label. On the 270 test objectives, v3 never promoted a smaller task to `managed-goal`; it split 7 of 115 `single` tasks into phases.

## How the labels were made

- The objectives and first labels were written by AI agents that could not see the classifier.
- `second_label` comes from a separate run of the same model family that saw only the text. It agreed on every row it labelled. `tuning/dev2` has no second label.
- No human has reviewed the labels, and agreement within one model family is weaker evidence than agreement between people.

## What this does not measure

The score covers the local rules only. No model runs, so it says nothing about how an agent behaves, whether a Skill was activated, or whether the finished work is better. It is not release-qualification evidence.

Both files are now public, so treat the test set as a regression check from here on. A new claim about unseen requests needs new objectives.
