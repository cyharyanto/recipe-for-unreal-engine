"""What the commands have in common: how an option is read, and how the project is named."""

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
