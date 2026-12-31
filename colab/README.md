# Colab build

Open build.ipynb in Google Colab. Set the Git clone URL and ref after the repository remote is configured. The notebook clones the selected revision, mounts Drive only for artifact export, installs Buildroot host dependencies and runs build.py inside /content.

Buildroot sources and compilation stay on the Colab VM's local filesystem for performance. Only release artifacts, checksums, manifest and logs are copied to Drive. A lost Colab VM must not lose source changes or be needed for runtime operation.
