import java.util.*;
import java.util.regex.Pattern;

public class Diagnostics {
    public static void main(String[] args) {
        Integer integer =
          1;
        Long wide = 1L;
        Double decimal = 1.;
        Float single = 1f;
        Short small =
          1;
        Byte tiny = 1;
        Boolean flag = true;
        Character character = 'x';
        var list = new ArrayList<String>();
        var map = new HashMap<String, String>();
        var buffer = new StringBuffer();
        String result = "";
        for (String value : List.of(
          "12",
          "34")) {
            result += value;
            decimal += Math.sqrt(144);
            if (value.matches("[0-9]+")) list.add(
              new String(value));
            Pattern.compile("[a-z]+");
            if (map.containsKey(value)) buffer.append(
              map.get(value));
        }
        System.out.println(
          result + ":" + list.size() + ":" + decimal);
    }
}
