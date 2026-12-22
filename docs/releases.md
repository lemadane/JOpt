# Publication preparation

No remote publication or release was performed. `0.1.0-SNAPSHOT` is a development
version. Local Maven installation used for integration testing is not a public release.
The GitHub/SCM metadata uses the proposed `lemadane/JOpt` location and must be confirmed
before a release; this workspace was initially empty and has no configured Git remote.

The Gradle build creates ordinary, sources and Javadoc JARs, reproducible archive
ordering/timestamps, Apache-2.0 POM metadata and optional in-memory signing.
The plugin project generates a Gradle plugin descriptor and marker publications.
The plugin uses Gradle's automatic plugin/marker publications; other modules use
`mavenJava`, avoiding duplicate publications for the plugin component.

Environment settings:

* `JOPT_SIGNING_KEY`, `JOPT_SIGNING_PASSWORD`: ASCII-armored signing key and passphrase.
* `JOPT_REPOSITORY_URL`, `JOPT_REPOSITORY_USER`, `JOPT_REPOSITORY_PASSWORD`: explicit
  Maven-compatible staging/repository destination and credentials.

No secrets belong in build files. With no repository destination, the configured
release destination is a local staging directory. Use `publishToMavenLocal` for local
integration. Remote `publish` requires maintainer authorization outside this build.

Maven Central requires verified namespace ownership, release versions, signatures,
validated POMs and the Central Portal upload/release process; the repository URL alone
is not an implemented Central Portal upload client. GitHub Packages can use its Maven
endpoint with authorized credentials. JitPack configuration installs artifacts with
the wrapper on JDK 21, but no hosted JitPack build was tested. Gradle Plugin Portal
publication still needs approved plugin metadata, ownership and publishing setup.
These services are preparation targets, not claims of published availability.

Before an authorized release:

1. Run CI, both supported JDK checks, integration fixtures and optional SIMD tests.
2. Review dependency changes, checksum baselines, sources/Javadocs, POMs and licenses.
3. Inspect class-file differences and actual benchmark results; do not relabel goals
   or recommendations as measured savings.
4. Confirm repository coordinates/SCM, choose a release version and verify signatures.
5. Request explicit authorization for the concrete destination and version, then publish.

CI does not upload artifacts to package repositories or create remote releases.
