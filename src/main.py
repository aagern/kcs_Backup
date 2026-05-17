"""CLI entrypoint for kcs-backup."""
import asyncio
from pathlib import Path

import typer

from src.client import KcsClient
from src.export import export_all
from src.importer import import_bundle
from src.users import export_users_reference

app = typer.Typer(name="kcs-backup", help="Export and import KCS configuration bundles.")


@app.command()
def export(
    url: str = typer.Option(
        ...,
        "--url",
        envvar="KCS_URL",
        help="KCS base URL (or set KCS_URL environment variable)",
    ),
    token: str = typer.Option(
        ...,
        "--token",
        envvar="KCS_TOKEN",
        help="Tron-Token value (or set KCS_TOKEN environment variable)",
    ),
    output: str = typer.Option(
        ".",
        "--output",
        help="Directory where bundle is written",
    ),
    no_verify_tls: bool = typer.Option(
        False,
        "--no-verify-tls",
        help="Skip TLS verification",
    ),
    host_header: str = typer.Option(
        None,
        "--host-header",
        help="Override Host header (e.g. kcs.demo.lab when connecting via tunnel)",
    ),
    namespace: str = typer.Option(
        "kcs",
        "--namespace",
        help="Kubernetes namespace for kubectl user export",
    ),
    skip_users: bool = typer.Option(
        False,
        "--skip-users",
        help="Skip the kubectl user export step",
    ),
) -> None:
    """Export KCS configuration to a bundle directory.

    Example:
        kcs-backup export --url https://kcs.demo.lab --token Ka5per5Ky! --output ./backups
    """
    client = KcsClient(url, token, verify_tls=not no_verify_tls, host_header=host_header or None)
    bundle_path = asyncio.run(export_all(client, Path(output)))
    typer.echo(f"Bundle exported to: {bundle_path}")

    if not skip_users:
        try:
            export_users_reference(namespace, bundle_path)
            typer.echo("User reference exported successfully.")
        except RuntimeError as e:
            typer.echo(f"Warning: Failed to export users: {e}", err=True)


@app.command(name="import-bundle")
def import_bundle_cmd(
    bundle: Path = typer.Argument(
        ...,
        help="Path to the bundle directory",
    ),
    url: str = typer.Option(
        ...,
        "--url",
        envvar="KCS_URL",
        help="KCS base URL (or set KCS_URL environment variable)",
    ),
    token: str = typer.Option(
        ...,
        "--token",
        envvar="KCS_TOKEN",
        help="Tron-Token value (or set KCS_TOKEN environment variable)",
    ),
    no_verify_tls: bool = typer.Option(
        False,
        "--no-verify-tls",
        help="Skip TLS verification",
    ),
) -> None:
    """Import a KCS configuration bundle to a target instance.

    Example:
        kcs-backup import-bundle ./backups/kcs-export-2026-01-01_00-00-00 --url https://kcs.demo.lab --token Ka5per5Ky!
    """
    client = KcsClient(url, token, verify_tls=not no_verify_tls)
    try:
        asyncio.run(import_bundle(client, bundle))
        typer.echo("Import complete.")
    except RuntimeError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
