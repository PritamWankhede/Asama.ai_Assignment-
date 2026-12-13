"""
Hardware Q&A Assistant — CLI entry point.
Run: python main.py
"""

import os
import sys
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.prompt import Prompt
from rich.markdown import Markdown
from assistant import HardwareAssistant

load_dotenv()
console = Console()


def main():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        console.print(
            "[bold red]Error:[/] GROQ_API_KEY not set. "
            "Add it to your .env file: GROQ_API_KEY=your_key_here"
        )
        sys.exit(1)

    assistant = HardwareAssistant(api_key=api_key)

    console.print(
        Panel(
            "[bold cyan]Hardware Q&A Assistant[/]\n"
            "[dim]Ask anything about your machine's hardware.[/]\n"
            "[dim]Type [bold]'exit'[/] or [bold]'quit'[/] to stop.[/]\n\n"
            "[yellow]Example questions:[/]\n"
            "  • How much RAM do I have?\n"
            "  • Can I add more RAM, and how much?\n"
            "  • Is my SSD NVMe?\n"
            "  • What GPU do I have?\n"
            "  • What CPU am I running?\n"
            "  • Tell me about my storage drives.",
            title="🖥️  Hardware Assistant",
            border_style="cyan",
        )
    )

    while True:
        try:
            user_input = Prompt.ask("\n[bold green]You[/]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/]")
            break

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit", "q"):
            console.print("[dim]Goodbye![/]")
            break

        with console.status("[bold yellow]Gathering hardware info...[/]", spinner="dots"):
            try:
                answer, tools_used = assistant.ask(user_input)
            except Exception as e:
                console.print(f"[bold red]Error:[/] {e}")
                continue

        # Show which tools were called
        if tools_used:
            tool_list = ", ".join(f"[cyan]{t}[/]" for t in tools_used)
            console.print(f"\n[dim]🔧 Tools used: {tool_list}[/]")

        console.print(
            Panel(
                Markdown(answer),
                title="[bold blue]Assistant[/]",
                border_style="blue",
            )
        )


if __name__ == "__main__":
    main()
