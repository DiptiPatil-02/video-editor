import os
from database import DatabaseManager
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

console = Console()

def show_supabase_dashboard():
    """Display a professional summary of Pro Analytics data from Supabase."""
    console.print(Panel.fit(
        "[bold cyan]AI VIDEO EDITOR[/bold cyan]\n[dim]Supabase Pro Analytics Dashboard v3.0[/dim]", 
        border_style="cyan",
        box=box.DOUBLE
    ))
    
    try:
        # 1. Overall Stats
        total_videos = DatabaseManager.execute_query("SELECT count(*) FROM videos;", fetch=True)[0][0]
        total_segments = DatabaseManager.execute_query("SELECT count(*) FROM segments;", fetch=True)[0][0]
        
        console.print(f"\n[bold white]Connected to:[/bold white] [green]{os.getenv('DB_HOST')}[/green]")
        console.print(f"[bold white]Total Assets:[/bold white] {total_videos}")
        console.print(f"[bold white]Total Highlights:[/bold white] {total_segments}\n")

        if total_videos == 0:
            console.print("[yellow]⚠ No data found on Supabase yet. Run 'python main.py' to process videos.[/yellow]")
            return

        # 2. Detailed Video Table
        table = Table(title="Pro Asset Analytics", box=box.ROUNDED)
        table.add_column("Filename", style="cyan", no_wrap=True)
        table.add_column("Res", justify="center", style="dim")
        table.add_column("FPS", justify="right", style="dim")
        table.add_column("Size (MB)", justify="right", style="magenta")
        table.add_column("Blur", justify="right", style="magenta")
        table.add_column("Faces", justify="center")
        table.add_column("Status", justify="center", style="bold green")

        query = """
        SELECT v.filename, v.resolution, v.fps, v.size_mb, a.blur_score, a.face_detected, v.status
        FROM videos v
        LEFT JOIN analysis a ON v.id = a.video_id
        ORDER BY v.created_at DESC;
        """
        rows = DatabaseManager.execute_query(query, fetch=True)

        for row in rows:
            face_icon = "✅" if row[5] else "❌"
            table.add_row(
                row[0],
                str(row[1]),
                f"{row[2]:.1f}",
                f"{row[3]:.1f}",
                f"{row[4]:.1f}" if row[4] is not None else "-",
                face_icon,
                str(row[6])
            )
        
        console.print(table)

        # 3. Top Highlights
        console.print("\n[bold underline magenta]Top 10 High-Intelligence Highlights[/bold underline magenta]")
        h_table = Table(box=box.SIMPLE)
        h_table.add_column("Rank", justify="right", style="dim")
        h_table.add_column("Score", justify="right", style="bold green")
        h_table.add_column("Source Video", style="cyan")
        h_table.add_column("Reason", style="italic white")
        h_table.add_column("Timing", justify="center")

        h_query = """
        SELECT s.score, v.filename, s.reason, s.start_time, s.end_time
        FROM segments s
        JOIN videos v ON s.video_id = v.id
        ORDER BY s.score DESC
        LIMIT 10;
        """
        h_rows = DatabaseManager.execute_query(h_query, fetch=True)

        for i, row in enumerate(h_rows):
            h_table.add_row(
                str(i+1),
                f"{row[0]:.3f}",
                row[1],
                str(row[2]) if row[2] else "AI Selected",
                f"{row[3]:.1f}s - {row[4]:.1f}s"
            )
        
        console.print(h_table)

    except Exception as e:
        console.print(f"[bold red]FATAL: Could not fetch data from Supabase:[/bold red] {e}")

if __name__ == "__main__":
    show_supabase_dashboard()
