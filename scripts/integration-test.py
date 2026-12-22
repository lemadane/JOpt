#!/usr/bin/env python3
"""Sequential integration checks: composite builds share this repository's outputs."""
from pathlib import Path
import os, subprocess, tempfile
root=Path(__file__).resolve().parent.parent
wrapper=str(root/'gradlew')
fixture=root/'integration-tests/gradle'
def run(*args):
    if str(args[0]) == wrapper and os.environ.get('JOPT_JAVA_INSTALLATIONS'):
        args = (*args, '-Porg.gradle.java.installations.paths=' + os.environ['JOPT_JAVA_INSTALLATIONS'])
    p=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print(p.stdout,flush=True)
    if p.returncode: raise SystemExit(p.returncode)
    return p.stdout
run(wrapper,'-p',str(fixture),'clean','build','joptAnalyze','--configuration-cache','--console=plain')
again=run(wrapper,'-p',str(fixture),'build','joptAnalyze','--configuration-cache','--console=plain')
# First invocation has a different task list; execute again to verify exact cache entry reuse.
again=run(wrapper,'-p',str(fixture),'build','joptAnalyze','--configuration-cache','--console=plain')
assert 'Reusing configuration cache' in again
assert ':compileJava UP-TO-DATE' in again and ':joptOptimizeClasses UP-TO-DATE' in again
javap=str(Path(os.environ.get('JAVA_HOME','/usr'))/'bin/javap')
if not Path(javap).exists(): javap='javap'
raw=run(javap,'-c',str(fixture/'build/classes/java/main/example/App.class'))
optimized=run(javap,'-c',str(fixture/'build/jopt-classes/main/example/App.class'))
assert 'iadd' in raw and 'iadd' not in optimized
for mode in ['ANALYZE','DISABLED']:
    run(wrapper,'-p',str(fixture),'clean','build','-PjoptMode='+mode,'--console=plain')
# Empty-source rebuild must remove previously transformed classes.
with tempfile.TemporaryDirectory(prefix='jopt-fixture-') as tmp:
    tmp=Path(tmp)
    (tmp/'settings.gradle').write_text("pluginManagement { includeBuild("+repr(str(root))+") }\nincludeBuild("+repr(str(root))+")\nrootProject.name='empty-source-test'\n")
    (tmp/'build.gradle').write_text("plugins { id 'java'; id 'io.github.lemadane.jopt' }; repositories { mavenCentral() }\n")
    src=tmp/'src/main/java/Only.java';src.parent.mkdir(parents=True);src.write_text('public class Only { public int f(int x) { return x+0; } }')
    run(wrapper,'-p',str(tmp),'jar','--console=plain')
    assert (tmp/'build/jopt-classes/main/Only.class').exists()
    src.unlink()
    run(wrapper,'-p',str(tmp),'jar','--console=plain')
    assert not (tmp/'build/jopt-classes/main/Only.class').exists()
run(wrapper,'-p',str(fixture),'clean','build','--build-cache','--console=plain')
restored=run(wrapper,'-p',str(fixture),'clean','build','--build-cache','--console=plain')
assert ':joptOptimizeClasses FROM-CACHE' in restored
print('All Gradle/Spring Boot integration checks passed.')
