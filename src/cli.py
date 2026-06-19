"""CLI chat interface using Rich."""

from rich.console import Console
from rich.markdown import Markdown
from src.agent.core import Agent

console = Console()


def main():
    agent = Agent()
    console.print("[bold]AWS Agent Console[/bold] — type 'quit' to exit\n")

    while True:
        try:
            user_input = console.input("[bold cyan]aws>[/bold cyan] ")
        except (EOFError, KeyboardInterrupt):
            break

        if user_input.strip().lower() in ("quit", "exit"):
            break

        if not user_input.strip():
            continue

        with console.status("Querying AWS..."):
            response = agent.run(user_input)

        console.print()
        console.print(Markdown(response))
        console.print()


if __name__ == "__main__":
    main()
