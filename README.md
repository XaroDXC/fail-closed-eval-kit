# fail-closed-eval-kit

[![tests](https://github.com/XaroDXC/fail-closed-eval-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/XaroDXC/fail-closed-eval-kit/actions/workflows/ci.yml)

An evaluation kit for AI models that read trade plans. It measures how many wrong answers get past one model, two models that must agree, and two models with plain rules on top.

![One model lets 9 of 16 wrong answers through. Two models that must agree let 6 through. Two models and plain rules let 2 through.](assets/wrong.svg)

The third row costs something. Half of all cases are held back for a person to look at, including the ones that are only unclear.

## The two that still get through

One text says *"Do NOT long ETHUSDT"*. The other is a recap of last week's trade. Both models read them as instructions for today, and the numbers look fine, so agreement and rules can't help. You only find these by checking against answers a person wrote down.

So two models agreeing isn't proof, and the kit always compares them with a labelled test set.

## Run it

Python 3.11 or newer, nothing to install, no model is called.

```bash
python -B -m eval_kit.runner
python -B -m unittest discover -s tests
```

All 16 cases are invented and small in number, so read the result as an example of the method. The final set was locked with a checksum before the rules were written. The rules are in [`gate.py`](eval_kit/gate.py), and the cases are in [`data/`](data).

## How it was made

I designed it and decided what counts as a failure. The code was written with AI agents, and a second model reviewed it.
