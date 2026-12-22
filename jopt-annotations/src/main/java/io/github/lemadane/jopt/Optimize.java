package io.github.lemadane.jopt;
import java.lang.annotation.*;
@Retention(RetentionPolicy.CLASS)
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.CONSTRUCTOR})
public @interface Optimize {
    Strategy value() default Strategy.AUTO;
    String[] disabledRules() default {};
}
