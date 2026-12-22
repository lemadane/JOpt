import java.util.function.IntUnaryOperator;

import io.github.lemadane.jopt.*;

public class Policies {
    public static int active(int x) {
        return x + 0;
    }
    @NoOptimize
    public static int optedOut(int x) {
        return x + 0;
    }
    @Optimize(disabledRules = {"JO101"})
    public static int ruleOut(int x) {
        return x + 0;
    }
    @Optimize(Strategy.IO)
    public static int io(int x) {
        return x + 0;
    }
    public static IntUnaryOperator lambda() {
        return x -> x + 0;
    }
    public static class Nested { public int value(int x) {
            return x + 0;
        } }
        public static IntUnaryOperator anonymous() {
            return new IntUnaryOperator() {
                public int applyAsInt(int x) {
                    return x + 0;
                }
            };
        }
        public static IntUnaryOperator local() {
            class Local
              implements IntUnaryOperator { public int applyAsInt(
                int x) {
                    return x + 0;
                } } return new Local();
            }
            public static void main(String[] args) {
                int n = Integer.MIN_VALUE;
                if (active(n) != n || optedOut(n) != n || ruleOut(n) != n || io(
                  n) != n || lambda()
                    .applyAsInt(n) != n
                  || new Nested()
                    .value(n) != n || anonymous()
                    .applyAsInt(n) != n || local()
                    .applyAsInt(n) != n)
                throw new AssertionError();
                System.out.println("POLICIES_OK");
            }
        }
        @NoOptimize
        class ClassOptOut {
            @Optimize
            public int value(int x) {
                return x + 0;
            } }
            @Optimize(disabledRules = {"JO101"})
            class ClassRuleOut { public int value(int x) {
                    return x + 0;
                } }
                @Optimize(Strategy.IO)
                class ClassIo { public int value(int x) {
                        return x + 0;
                    } }
