"""What the commands have in common: how an option is read, how the project is named, and how a command is chosen."""

import inspect

from project import Project


def take_option(arguments, name, default=None):
    """The value that follows an option such as --size, and the arguments without both."""
    if name not in arguments:
        return default, list(arguments)
    at = arguments.index(name)
    if at + 1 == len(arguments):
        raise SystemExit(f"{name} needs a value after it.")
    return arguments[at + 1], [*arguments[:at], *arguments[at + 2 :]]


def take_project(arguments):
    """The project that --project names, or the one found without it, and the other arguments."""
    folder, others = take_option(arguments, "--project")
    return Project.find(folder), others


def asks_for_help(arguments):
    """No command at all counts too, with or without a project."""
    others = take_option(arguments, "--project")[1]
    return not others or others[0] in ("-h", "--help")


def run_command(arguments, commands, usage, given=lambda project: project):
    """Runs the one of these commands that is named. Each gets the project, or what `given` makes of it, and then its own arguments."""
    if asks_for_help(arguments):
        print(usage)
        return
    project, (name, *rest) = take_project(arguments)
    if name not in commands:
        raise SystemExit(f"Unknown command {name!r}.\n{usage}")
    try:
        inspect.signature(commands[name]).bind(project, *rest)
    except TypeError as error:
        raise SystemExit(f"{name}: {error}.\n{usage}") from None
    commands[name](given(project), *rest)
