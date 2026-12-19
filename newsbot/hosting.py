"""Give Instagram a temporary public link to each image, then delete it.

Instagram's API downloads images from a public URL; it can't take a file upload for images.
The images are pushed to a throwaway branch (tmp-media-<run id>) of this public repository,
used for the few minutes of publishing, and the branch is deleted straight after, whether the
publish worked or not. Nothing reaches main.
"""
import os, shutil, subprocess, tempfile, time, urllib.request


class TempHost:
    def __init__(self, files):
        self.repo = os.environ["GITHUB_REPOSITORY"]
        self.token = os.environ["GH_TOKEN"]
        self.branch = f"tmp-media-{os.environ.get('GITHUB_RUN_ID', int(time.time()))}-{int(time.time())}"
        self.remote = f"https://x-access-token:{self.token}@github.com/{self.repo}.git"
        tmp = tempfile.mkdtemp()
        try:
            for f in files:
                shutil.copy(f, tmp)
            git = lambda *a: subprocess.run(["git", *a], cwd=tmp, check=True, capture_output=True)  # noqa: E731
            git("init", "-q", "-b", self.branch)
            git("add", ".")
            git("-c", "user.name=duniya-daily-bot", "-c", "user.email=duniya-daily-bot@users.noreply.github.com",
                "commit", "-qm", "temporary media for one Instagram post")
            git("push", "-q", self.remote, self.branch)
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp, capture_output=True, text=True).stdout.strip()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.base = f"https://raw.githubusercontent.com/{self.repo}/{sha}"
        first = f"{self.base}/{os.path.basename(files[0])}"
        for _ in range(12):
            try:
                urllib.request.urlopen(urllib.request.Request(first, method="HEAD"), timeout=20)
                break
            except Exception:
                time.sleep(5)

    def url(self, path):
        return f"{self.base}/{os.path.basename(path)}"

    def delete(self):
        r = subprocess.run(["git", "push", "-q", self.remote, "--delete", self.branch], capture_output=True, text=True)
        print("Temporary media deleted." if r.returncode == 0 else f"Could not delete {self.branch}: {r.stderr[-200:]}")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.delete()
