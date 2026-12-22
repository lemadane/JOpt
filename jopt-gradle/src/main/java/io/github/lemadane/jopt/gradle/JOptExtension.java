package io.github.lemadane.jopt.gradle;
import org.gradle.api.provider.*;
/** Configuration uses lazy Gradle properties for tracked task inputs. */
public abstract class JOptExtension {
    public JOptExtension() {
        getEnabled().convention(true); getMode().convention("SAFE"); getStrategy().convention("BALANCED");
        getReport().convention(true); getDisabledRules().convention(java.util.List.of());
        getVectorization().convention(false); getParallelization().convention(false); getProfiling().convention(false);
    }
    public abstract Property<Boolean> getEnabled();
    public abstract Property<String> getMode();
    public abstract Property<String> getStrategy();
    public abstract Property<Boolean> getReport();
    public abstract ListProperty<String> getDisabledRules();
    public abstract Property<Boolean> getVectorization();
    public abstract Property<Boolean> getParallelization();
    public abstract Property<Boolean> getProfiling();
}
