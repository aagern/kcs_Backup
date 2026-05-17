"""Tests for user account export via kubectl + PostgreSQL — TDD: tests first."""
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from src.users import export_users_reference


class TestExportUsersReference:
    """Test suite for export_users_reference function."""

    def test_export_users_happy_path(self, tmp_path: Path):
        """Happy path: mock kubectl exec returning pipe-delimited output with 2 users.

        Verifies:
        - 2 user dicts in result
        - users-REFERENCE.json file written with correct content
        """
        # Mock subprocess.run output
        kubectl_output = "alice|alice@corp.com|admin\nbob|bob@corp.com|viewer\n"
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = kubectl_output
        mock_result.stderr = ""

        with patch("subprocess.run", return_value=mock_result) as mock_run:
            users = export_users_reference(
                namespace="default",
                output_dir=tmp_path,
                pod_selector="kcs-postgresql",
            )

        # Assert function was called with correct command
        assert mock_run.called
        call_args = mock_run.call_args
        assert call_args[0][0] == [
            "kubectl", "exec", "-n", "default",
            "deployment/kcs-postgresql",
            "--", "psql", "-U", "kcs", "-d", "kcs",
            "-t", "-A", "-F", "|",
            "-c", "SELECT u.username, u.email, r.name as role\nFROM users u\nJOIN user_roles ur ON u.id = ur.user_id\nJOIN roles r ON r.id = ur.role_id\nORDER BY u.username;"
        ]

        # Assert 2 users returned
        assert len(users) == 2
        assert users[0] == {"username": "alice", "email": "alice@corp.com", "role": "admin"}
        assert users[1] == {"username": "bob", "email": "bob@corp.com", "role": "viewer"}

        # Assert output file written
        output_file = tmp_path / "users-REFERENCE.json"
        assert output_file.exists()

        # Assert file content
        file_data = json.loads(output_file.read_text())
        assert len(file_data) == 2
        assert file_data[0]["username"] == "alice"
        assert file_data[1]["username"] == "bob"

    def test_export_users_kubectl_failure(self, tmp_path: Path):
        """kubectl failure: mock returncode=1 and stderr.

        Verifies:
        - RuntimeError raised containing stderr text
        """
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stderr = "Error: pod not found in deployment/kcs-postgresql"

        with patch("subprocess.run", return_value=mock_result):
            with pytest.raises(RuntimeError, match="kubectl exec failed"):
                export_users_reference(
                    namespace="default",
                    output_dir=tmp_path,
                    pod_selector="kcs-postgresql",
                )

    def test_export_users_blank_and_invalid_lines_ignored(self, tmp_path: Path):
        """Blank/header lines and invalid data are ignored.

        Verifies:
        - Empty lines skipped
        - Lines without exactly 3 parts skipped
        - Only valid 3-part lines returned
        """
        # Output with blank lines and invalid lines
        kubectl_output = (
            "alice|alice@corp.com|admin\n"
            "\n"  # blank line
            "bob|bob@corp.com|viewer|extra\n"  # 4 parts (invalid)
            "charlie|charlie@corp.com\n"  # 2 parts (invalid)
            "\n"
            "diana|diana@corp.com|editor\n"
            "eve|eve@corp.com|viewer\n"  # valid
        )
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = kubectl_output
        mock_result.stderr = ""

        with patch("subprocess.run", return_value=mock_result):
            users = export_users_reference(
                namespace="default",
                output_dir=tmp_path,
                pod_selector="kcs-postgresql",
            )

        # Assert only valid 3-part lines returned
        assert len(users) == 3
        assert users[0]["username"] == "alice"
        assert users[1]["username"] == "diana"
        assert users[2]["username"] == "eve"
        # bob should NOT be in result (4 parts)
        assert all(u["username"] != "bob" for u in users)
        # charlie should NOT be in result (2 parts)
        assert all(u["username"] != "charlie" for u in users)

        # Assert output file also has only valid users
        output_file = tmp_path / "users-REFERENCE.json"
        file_data = json.loads(output_file.read_text())
        assert len(file_data) == 3
