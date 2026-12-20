# Contributing to Pyminette

First of all, thanks for your interest in Pyminette!

Whether you want to fix a bug, improve the documentation, add a feature, write tests or simply experiment with something, contributions are welcome.

**You don't need to be an experienced developer to contribute, being a mammal with
eyes to see and hands to type are the only requirements to participate.**

Pyminette is a project built around the idea of learning together. It's used at 42 Bangkok, but it's not limited to 42 students. If you find it useful and want to help make it better, you're more than welcome!

## Getting started

### 1. Fork and clone

Fork the repository on GitHub, then clone your fork:

```sh
git clone https://github.com/YoannNouveau/pyminette.git
cd pyminette
```

### 2. Set up your environment

Create and activate a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Install Pyminette and its development dependencies:

```sh
python3 -m pip install -e .
```

Make sure Flake8, Mypy, Ruff and the project's test dependencies are available in your environment.

You're ready to go!

## Developing

A few things to keep in mind when working on Pyminette:

- Keep implementations simple and readable.
- Follow the existing naming conventions and coding style.
- Add type annotations to new functions and methods.
- Avoid unnecessary dependencies.
- Preserve compatibility with Python 3.10+.
- Add or update tests when changing functionality.
- Update the documentation when changing user-facing behavior.

Don't worry about getting everything perfect on your first attempt. Pull requests are also a place to discuss implementations and learn from each other.

### Tests

Pyminette has an automated test suite with over 200 tests covering its functionality.

Please run the test suite before submitting a pull request and make sure your changes don't break existing tests.

```sh
pytest
```

New functionality should ideally come with tests covering its expected behavior.

### Code quality

Before submitting your changes, run Pyminette against the project:

```sh
pyminette
```

For optional docstring checks:

```sh
pyminette -d
```

Make sure your changes pass the configured checks.


## Finding something to work on

Not sure where to start?

Have a look at the [open issues](https://github.com/YoannNouveau/pyminette/issues)!

Issues marked with `good first issue` are intended to be approachable starting points for new contributors.

You can also:

- Report a bug.
- Suggest a feature.
- Improve existing documentation.
- Add missing tests.
- Investigate something that could be improved.

Have an idea that isn't covered by an existing issue? Feel free to open one and discuss it!

For larger changes, it's a good idea to discuss your approach before spending time implementing it.

## Pull requests

Once you're happy with your changes, open a pull request against the `main` branch.

A few things to remember:

1. Keep changes focused whenever possible.
2. Explain what your changes do and why.
3. Link any related issues.
4. Mention whether you've added or updated tests.
5. Make sure the available checks pass.

Don't worry if your pull request isn't perfect. Feedback and discussion are part of the process.

And if it's your first time contributing to the project, then by all means,
don't forget to add
yourself to `CONTRIBUTORS.md`!

## AI Usage

I can't really forbid the use of AI, but if you throw a 10K+ line PR, I'm
sending that thing right back at you with a "nope tl;dr".

The goal is to spend time and actually learn thing. This whole project could
very likely be remade in a single prompt to Claude to make no mistake. It'd be
counter-productive, but at the same time we do use AI to code/learn, so yeah.
Find the right balance! The line is at whether you can defend your pull request
as if it was a proper 42 evaluation, then you're good. If you vibe-pooped a
feature for the sake of adding a feature... nope.

## A final word

Pyminette isn't just about building another Python tool.

The goal is to build something useful together, share knowledge and give everyone an opportunity to participate in a real project.

Whether it's your first pull request or your hundredth, whether you're fixing a one-line typo or implementing an entirely new feature, you're welcome here.

**Have fun, experiment, break things (preferably not in `main`), and let's build something together! :D**
