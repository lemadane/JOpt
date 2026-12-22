# Security and correctness reports

Do not post credentials or private application source in public reports. For a security
issue, use the repository host's private vulnerability reporting facility if enabled;
otherwise contact the maintainer through their published private contact channel.
No unverified security email address is provided here.

JOpt consumes source/class files inside the build trust boundary. It is not a sandbox
for hostile compilers, annotation processors or malformed class files. Use trusted
build inputs. Compiler or transformation errors fail visibly. Keep raw class output
until verification and packaging succeed. Do not run generated optimizer code on
production application directories in place.

For a behavioral regression, report JDK/Gradle versions, rule ID, minimal reproducer,
mode, raw and transformed behavior, and the applicable annotations. Disable JO101 or
use ANALYZE while investigating. Supported baseline: JDK 21; JDK 25 validation is
included. The optional incubator module is JDK 21-specific.
