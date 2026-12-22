"""Real Gradle/Maven consumers: configuration, processors, resources and final artifacts."""
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from .support import E2ECase, ROOT


class BuildToolsE2E(E2ECase):
    def project(self, name="consumer", extra=""):
        project = self.work / name
        project.mkdir()
        (project / "settings.gradle").write_text(
            f"pluginManagement {{ includeBuild({str(ROOT)!r}) }}\n"
            f"includeBuild({str(ROOT)!r})\nrootProject.name='e2e-consumer'\n")
        (project / "build.gradle").write_text('''
plugins { id 'application'; id 'io.github.lemadane.jopt' }
repositories { mavenCentral() }
java { toolchain { languageVersion = JavaLanguageVersion.of(JDK_VERSION) } }
tasks.withType(JavaCompile).configureEach { options.release = 21 }
application { mainClass = 'example.App' }
jar { manifest { attributes 'Main-Class': 'example.App' } }
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}
test { useJUnitPlatform() }
sourceSets {
    integration {
        compileClasspath += sourceSets.main.output
        runtimeClasspath += sourceSets.main.output
    }
}
jopt {
    enabled = !providers.gradleProperty('disableJopt').isPresent()
    mode = providers.gradleProperty('mode').getOrElse('SAFE')
    strategy = providers.gradleProperty('strategy').getOrElse('BALANCED')
    report = !providers.gradleProperty('noReports').isPresent()
    disabledRules = providers.gradleProperty('disabledRules').map { it.split(',').toList() }.getOrElse([])
    vectorization = providers.gradleProperty('vectorization').isPresent()
    parallelization = providers.gradleProperty('parallelization').isPresent()
    profiling = providers.gradleProperty('profiling').isPresent()
}
'''.replace("JDK_VERSION", str(self.ctx.major)) + extra)
        files = {
            "src/main/java/example/App.java": '''package example;
public class App {
    public static int identity(int n) { return n+0; }
    public static void main(String[] args) throws Exception {
        Integer number = 7;
        if (identity(number) != 7) throw new AssertionError();
        try (var in = App.class.getResourceAsStream("/message.txt")) {
            if (in == null || !new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8).equals("resource\\n")) throw new AssertionError();
        }
        System.out.println("APP_OK");
    }
}
''',
            "src/main/resources/message.txt": "resource\n",
            "src/test/java/example/AppTest.java": '''package example;
class AppTest {
    @org.junit.jupiter.api.Test void identity() {
        org.junit.jupiter.api.Assertions.assertEquals(Integer.MIN_VALUE, App.identity(Integer.MIN_VALUE));
    }
}
''',
            "src/integration/java/example/Other.java": '''package example;
public class Other { public static int identity(int n) { return App.identity(n)+0; } }
'''
        }
        for relative, text in files.items():
            target = project / relative; target.parent.mkdir(parents=True, exist_ok=True); target.write_text(text)
        return project

    def gradle(self, project, *args, failure=False):
        return self.ctx.run(self.ctx.wrapper, "-p", project, *args,
                            f"-Porg.gradle.java.installations.paths={self.ctx.java_home},{self.ctx.vector_home}",
                            "--console=plain", failure=failure)

    def packaged(self, project, transformed=True):
        jar = project / "build/libs/e2e-consumer.jar"
        raw = project / "build/classes/java/main/example/App.class"
        expected = project / "build/jopt-classes/main/example/App.class" if transformed else raw
        with zipfile.ZipFile(jar) as archive:
            self.assertEqual(expected.read_bytes(), archive.read("example/App.class"))
            self.assertEqual(b"resource\n", archive.read("message.txt"))
            self.assertFalse(any(n.startswith(("org/objectweb/asm/", "io/github/lemadane/jopt/")) for n in archive.namelist()))
        result = self.ctx.run(self.ctx.java_home / "bin/java", "-Xverify:all", "-jar", jar)
        self.assertEqual("APP_OK\n", result.stdout)
        return raw, expected

    def test_gradle_default_safe_packages_resources_and_all_source_sets(self):
        project = self.project()
        result = self.gradle(project, "build", "integrationClasses", "run", "joptAnalyze", "joptReport")
        self.assertIn("APP_OK", result.stdout)
        raw, expected = self.packaged(project)
        self.assertNotEqual(raw.read_bytes(), expected.read_bytes())
        test_results = list((project / "build/test-results/test").glob("TEST-*.xml"))
        self.assertTrue(test_results, "The consumer's tests must actually execute")
        for xml in test_results:
            suite = ET.parse(xml).getroot()
            self.assertGreater(int(suite.attrib["tests"]), 0)
            self.assertEqual("0", suite.attrib["failures"])
            self.assertEqual("0", suite.attrib["errors"])
        report_root = project / "build/reports/jopt"
        findings = json.loads((report_root / "main/analysis/analysis.json").read_text())
        self.assertIn("JO001", {f["ruleId"] for f in findings})
        for source_set in ("main", "test", "integration"):
            self.assertTrue((report_root / source_set / "transformations.json").is_file())
            self.assertTrue((report_root / ("analyze-" + source_set) / "analysis.sarif").is_file())
            self.assertTrue((project / "build/jopt-classes" / source_set).is_dir())

    def test_gradle_rule_exclusion_and_io_strategy(self):
        project = self.project()
        self.gradle(project, "build", "-PdisabledRules=JO001,JO101")
        raw, output = self.packaged(project)
        self.assertEqual(raw.read_bytes(), output.read_bytes())
        reports = project / "build/reports/jopt/main"
        self.assertEqual([], json.loads((reports / "transformations.json").read_text()))
        self.assertEqual([], json.loads((reports / "analysis/analysis.json").read_text()))
        self.gradle(project, "clean", "build", "-Pstrategy=IO")
        self.packaged(project, transformed=False)
        self.assertFalse((project / "build/jopt-classes").exists())
        self.assertEqual([], json.loads((reports / "analysis/analysis.json").read_text()))

    def test_gradle_enabled_false_disables_all_compiler_and_optimizer_work(self):
        project = self.project()
        result = self.gradle(project, "build", "joptReport", "-PdisableJopt")
        self.packaged(project, transformed=False)
        self.assertNotIn("JOpt Compilation Report", result.stderr)
        self.assertFalse((project / "build/reports/jopt").exists())
        self.assertFalse((project / "build/jopt-classes").exists())

    def test_gradle_report_false_allows_paths_with_spaces(self):
        project = self.project("project with spaces")
        result = self.gradle(project, "jar", failure=True)
        self.assertIn("cannot contain whitespace", result.stdout + result.stderr)
        self.gradle(project, "clean", "build", "-PnoReports")
        self.packaged(project)
        self.assertFalse((project / "build/reports/jopt").exists())
        # Explicit report tasks still report, independently of report=false during a normal build.
        ordinary = self.project("ordinary")
        self.gradle(ordinary, "build", "joptReport", "-PnoReports")
        self.assertFalse((ordinary / "build/reports/jopt/main").exists())
        self.assertTrue((ordinary / "build/reports/jopt/analyze-main/analysis.json").exists())

    def test_gradle_rejects_unsupported_options_and_mixed_outputs(self):
        project = self.project()
        for prop, message in (("mode=EXPERIMENTAL", "Unsupported JOpt mode"),
                              ("strategy=UNKNOWN", "Unknown JOpt strategy"),
                              ("disabledRules=JO999", "Unknown JOpt rule"),
                              ("vectorization", "not implemented"),
                              ("parallelization", "not implemented"),
                              ("profiling", "not implemented")):
            result = self.gradle(project, "jar", "-P" + prop, failure=True)
            self.assertIn(message, result.stdout + result.stderr, prop)
        mixed = self.project("mixed", "\nsourceSets.main.output.classesDirs.from(layout.buildDirectory.dir('foreign'))\n")
        result = self.gradle(mixed, "jar", failure=True)
        self.assertIn("Java-only source sets", result.stdout + result.stderr)
        self.gradle(mixed, "jar", "-Pmode=ANALYZE")
        self.packaged(mixed, transformed=False)

    def test_gradle_preserves_existing_annotation_processors(self):
        source = self.source("Generate.java", '''
import javax.annotation.processing.*;
import javax.lang.model.element.*;
import java.util.*;
@SupportedAnnotationTypes("*")
public class Generate extends AbstractProcessor {
    private boolean generated;
    public javax.lang.model.SourceVersion getSupportedSourceVersion() { return javax.lang.model.SourceVersion.latestSupported(); }
    public boolean process(Set<? extends TypeElement> annotations, RoundEnvironment round) {
        if (!generated && !round.processingOver()) {
            generated=true;
            try (var out=processingEnv.getFiler().createSourceFile("generated.Generated").openWriter()) {
                out.write("package generated; public class Generated { public static int value() { return 7; } }");
            } catch (java.io.IOException e) { throw new IllegalStateException(e); }
        }
        return false;
    }
}
''')
        classes, _ = self.compile(source, "processor-classes")
        service = classes / "META-INF/services/javax.annotation.processing.Processor"
        service.parent.mkdir(parents=True); service.write_text("Generate\n")
        project = self.project(extra="\ndependencies { annotationProcessor files('processor.jar') }\n")
        self.ctx.run(self.ctx.java_home / "bin/jar", "--create", "--file", project / "processor.jar", "-C", classes, ".")
        app = project / "src/main/java/example/App.java"
        app.write_text(app.read_text().replace("Integer number = 7", "Integer number = generated.Generated.value()"))
        self.gradle(project, "build", "joptAnalyze")
        self.packaged(project)
        with zipfile.ZipFile(project / "build/libs/e2e-consumer.jar") as archive:
            self.assertIn("generated/Generated.class", archive.namelist())

    def test_spring_boot_modes_configuration_cache_build_cache_and_source_deletion(self):
        result = self.ctx.run(sys.executable, ROOT / "scripts/integration-test.py", timeout=600)
        self.assertIn("All Gradle/Spring Boot integration checks passed", result.stdout)

    def test_maven_modes_repeated_build_and_packaged_bytecode(self):
        fixture = ROOT / "integration-tests/maven"
        target = fixture / "target"
        for mode in ("SAFE", "ANALYZE", "DISABLED", "SAFE"):
            args = ("clean", "verify") if mode == "SAFE" and not target.exists() else ("verify",)
            # Always start this test from a clean consumer build.
            if mode == "SAFE" and not hasattr(self, "maven_started"):
                args = ("clean", "verify"); self.maven_started = True
            self.ctx.run("mvn", "-B", "-f", fixture / "pom.xml", *args, "-Djopt.mode=" + mode)
            raw = (target / "classes/example/Example.class").read_bytes()
            output = (target / "jopt-classes/example/Example.class").read_bytes()
            findings = json.loads((target / "jopt-report.json").read_text())
            self.assertEqual(mode == "SAFE", raw != output)
            self.assertEqual(mode == "SAFE", bool(findings))
            with zipfile.ZipFile(target / "jopt-maven-example-1.0-SNAPSHOT.jar") as archive:
                self.assertEqual(output, archive.read("example/Example.class"))
                self.assertEqual(b"maven resource\n", archive.read("payload.txt"))
            result = self.ctx.run(self.ctx.java_home / "bin/java", "-Xverify:all", "-cp",
                                  target / "jopt-maven-example-1.0-SNAPSHOT.jar", "example.Example")
            self.assertEqual("MAVEN_OK\n", result.stdout)
            test_results = list((target / "surefire-reports").glob("TEST-*.xml"))
            self.assertTrue(test_results, "Surefire must execute the consumer's tests")
            for xml in test_results:
                suite = ET.parse(xml).getroot()
                self.assertGreater(int(suite.attrib["tests"]), 0)
                self.assertEqual("0", suite.attrib["failures"])
                self.assertEqual("0", suite.attrib["errors"])

    def test_publication_jars_sources_javadoc_metadata_and_runtime_dependencies(self):
        for module in ("jopt-annotations", "jopt-core", "jopt-compiler", "jopt-optimizer", "jopt-runtime", "jopt-profiler", "jopt-vector", "jopt-gradle"):
            jars = list((ROOT / module / "build/libs").glob("*.jar"))
            self.assertTrue(any(p.name.endswith("-sources.jar") for p in jars), module)
            self.assertTrue(any(p.name.endswith("-javadoc.jar") for p in jars), module)
            main = [p for p in jars if not p.name.endswith(("-sources.jar", "-javadoc.jar"))]
            self.assertEqual(1, len(main))
            with zipfile.ZipFile(main[0]) as archive:
                for name in archive.namelist():
                    if name.endswith(".class"):
                        self.assertEqual(65, int.from_bytes(archive.read(name)[6:8], "big"), name)
                if module in ("jopt-runtime", "jopt-profiler", "jopt-annotations"):
                    self.assertFalse(any(n.startswith("org/") for n in archive.namelist()))
        namespace = {"m": "http://maven.apache.org/POM/4.0.0"}
        for module in ("jopt-annotations", "jopt-core", "jopt-compiler", "jopt-optimizer"):
            pom = ET.parse(ROOT / module / "build/publications/mavenJava/pom-default.xml").getroot()
            self.assertEqual("io.github.lemadane", pom.findtext("m:groupId", namespaces=namespace))
            self.assertIn("Apache", pom.findtext("m:licenses/m:license/m:name", namespaces=namespace))
            self.assertTrue(pom.findtext("m:scm/m:connection", namespaces=namespace))

    def test_benchmark_command_runs_real_four_variant_fixtures(self):
        report = self.work / "smoke.json"
        self.ctx.run(self.ctx.wrapper, ":jopt-benchmarks:jmh", f"-PjavaVersion={self.ctx.major}",
                     f"-Porg.gradle.java.installations.paths={self.ctx.java_home},{self.ctx.vector_home}",
                     "-PjmhArgs=.* -f 1 -wi 1 -i 1 -w 100ms -r 100ms -prof gc -rf json -rff " + str(report),
                     "--console=plain")
        rows = json.loads(report.read_text())
        self.assertEqual({"baseline", "analysisOnly", "safe", "manual"}, {r["benchmark"].rsplit(".", 1)[1] for r in rows})
        for row in rows:
            self.assertEqual(1, len(row["primaryMetric"]["rawData"]))
            self.assertEqual(1, len(row["primaryMetric"]["rawData"][0]))
            self.assertGreater(row["primaryMetric"]["score"], 0)
        raw = ROOT / "jopt-benchmarks/build/classes/java/safe/bench/safe/Work.class"
        optimized = ROOT / "jopt-benchmarks/build/safe-optimized/bench/safe/Work.class"
        self.assertNotEqual(raw.read_bytes(), optimized.read_bytes())

    def test_maven_invalid_mode_fails_before_packaging(self):
        fixture = ROOT / "integration-tests/maven"
        result = self.ctx.run("mvn", "-B", "-f", fixture / "pom.xml", "clean", "verify",
                              "-Djopt.mode=EXPERIMENTAL", failure=True)
        self.assertIn("No experimental transformations", result.stdout + result.stderr)
        self.assertFalse((fixture / "target/jopt-maven-example-1.0-SNAPSHOT.jar").exists())
