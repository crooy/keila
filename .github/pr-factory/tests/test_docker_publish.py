"""Checks for the fork's Docker build and image hardening."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CI = (ROOT / ".github/workflows/ci.yml").read_text()
DOCKERFILE = (ROOT / "ops/Dockerfile").read_text()
DOCKERIGNORE = (ROOT / ".dockerignore").read_text()
BUILD_JOB = CI.split("\n  build:\n", 1)[1]
FINAL_STAGE = DOCKERFILE.rsplit("FROM elixir:1.20-otp-29-alpine", 1)[1]


class DockerPublish(unittest.TestCase):
    def test_build_runs_only_for_fork_main_pushes(self):
        self.assertIn("github.repository == 'crooy/keila'", BUILD_JOB)
        self.assertIn("github.event_name == 'push'", BUILD_JOB)
        self.assertIn("github.ref == 'refs/heads/main'", BUILD_JOB)

    def test_build_uses_a_main_only_environment_and_serializes_publishes(self):
        self.assertIn("environment: registry", BUILD_JOB)
        self.assertIn("concurrency:", BUILD_JOB)
        self.assertIn("cancel-in-progress: false", BUILD_JOB)

    def test_build_waits_for_the_two_fork_test_suites(self):
        needs = BUILD_JOB.split("needs:", 1)[1].split("runs-on:", 1)[0]
        self.assertIn("test-agplv3", needs)
        self.assertIn("test-with-extra", needs)
        self.assertNotIn("test-cloud", needs)

    def test_build_publishes_latest_and_commit_tags_to_forgejo(self):
        self.assertIn("registry: git.mooivancrooy.nl", BUILD_JOB)
        self.assertIn("username: ${{ vars.FORGEJO_REGISTRY_USER }}", BUILD_JOB)
        self.assertIn("password: ${{ secrets.FORGEJO_REGISTRY_TOKEN }}", BUILD_JOB)
        self.assertIn("git.mooivancrooy.nl/crooy/keila:latest", BUILD_JOB)
        self.assertIn("git.mooivancrooy.nl/crooy/keila:${{ github.sha }}", BUILD_JOB)

    def test_fork_build_does_not_need_the_cloud_license(self):
        self.assertNotIn("KEILA_CLOUD_LICENSE", BUILD_JOB)
        self.assertIn("KEILA_CLOUD=0", BUILD_JOB)

    def test_npm_allows_only_root_git_dependencies(self):
        self.assertIn("npm ci --prefix ./assets --allow-git=root", DOCKERFILE)


class DockerHardening(unittest.TestCase):
    def test_final_image_runs_as_a_dedicated_non_root_user(self):
        self.assertIn("USER 1001:1001", FINAL_STAGE)

    def test_final_image_upgrades_base_packages_without_cache(self):
        self.assertIn("apk upgrade --no-cache", FINAL_STAGE)
        self.assertIn("apk add --no-cache openssl", FINAL_STAGE)

    def test_build_stage_has_an_explicit_workdir(self):
        build_stage = DOCKERFILE.split("FROM elixir:1.20-otp-29-alpine AS build", 1)[1]
        self.assertIn("WORKDIR /app", build_stage)


    def test_release_copy_uses_the_build_workdir(self):
        self.assertIn("COPY --from=build /app/_build/prod/rel/keila ${HOME}", FINAL_STAGE)
    def test_docker_context_excludes_git_and_local_files(self):
        for entry in (".git", ".github", ".pi", "uploads"):
            self.assertIn(entry, DOCKERIGNORE.splitlines())


if __name__ == "__main__":
    unittest.main()
