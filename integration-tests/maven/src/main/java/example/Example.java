package example;
public class Example {
    public static long sum(long x) { return x+0L; }
    public static void main(String[] args) throws Exception {
        if (sum(Long.MIN_VALUE) != Long.MIN_VALUE) throw new AssertionError();
        try (var in = Example.class.getResourceAsStream("/payload.txt")) {
            if (in == null || !new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8).equals("maven resource\n")) throw new AssertionError();
        }
        System.out.println("MAVEN_OK");
    }
}
