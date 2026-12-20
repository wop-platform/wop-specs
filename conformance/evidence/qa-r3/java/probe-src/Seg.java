import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

/**
 * QA R3：按 java.net.URI（与 SDK 同一套解析规则）取每条探针的 authority、最后一个 @ 之前的段、host，
 * 解析失败时另给启发式结果。用法：Seg <out.tsv> <probe files...>
 */
public class Seg {

    public static void main(String[] a) throws Exception {
        List<String> out = new ArrayList<>();
        for (int i = 1; i < a.length; i++) {
            for (String line : Files.readAllLines(Paths.get(a[i]), StandardCharsets.UTF_8)) {
                if (line.isEmpty()) {
                    continue;
                }
                int tab = line.indexOf('\t');
                String id = line.substring(0, tab);
                String v = unescape(line.substring(tab + 1));
                String s = v.trim();
                String parse = "ok";
                String auth = "";
                String ui = "";
                String host = "";
                try {
                    URI u = new URI(s);
                    auth = String.valueOf(u.getRawAuthority());
                    host = String.valueOf(u.getHost());
                    if (u.getRawAuthority() != null) {
                        int at = u.getRawAuthority().lastIndexOf('@');
                        ui = at < 0 ? "" : u.getRawAuthority().substring(0, at);
                    }
                } catch (Exception e) {
                    parse = "URISyntaxException";
                }
                out.add(id + "\t" + parse + "\t" + esc(auth) + "\t" + esc(ui) + "\t" + esc(host)
                        + "\t" + esc(heuristic(s)) + "\t" + (s.indexOf('@') >= 0 ? "has-at" : "no-at"));
            }
        }
        Files.write(Paths.get(a[0]), out, StandardCharsets.UTF_8);
        System.out.println("rows=" + out.size() + " java.version=" + System.getProperty("java.version"));
    }

    /** 最后一个 @ 之前：去掉 scheme 与前导 /，截到第一个 / ? # 之前。 */
    static String heuristic(String s) {
        int at = s.lastIndexOf('@');
        if (at < 0) {
            return "";
        }
        String seg = s.substring(0, at).replaceFirst("^[A-Za-z][A-Za-z0-9+.-]*:", "");
        int slash = 0;
        while (slash < seg.length() && seg.charAt(slash) == '/') {
            slash++;
        }
        seg = seg.substring(slash);
        int end = seg.length();
        for (int i = 0; i < seg.length(); i++) {
            char c = seg.charAt(i);
            if (c == '/' || c == '?' || c == '#') {
                end = i;
                break;
            }
        }
        return seg.substring(0, end);
    }

    static String esc(String s) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '\\') {
                sb.append("\\\\");
            } else if (c == '\t') {
                sb.append("\\t");
            } else if (c == '\n') {
                sb.append("\\n");
            } else if (c == '\r') {
                sb.append("\\r");
            } else if (c < 0x20 || c == 0x7f) {
                sb.append(String.format("\\u%04x", (int) c));
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }

    static String unescape(String literal) {
        StringBuilder sb = new StringBuilder();
        for (int i = 1; i < literal.length() - 1; i++) {
            char c = literal.charAt(i);
            if (c != '\\') {
                sb.append(c);
                continue;
            }
            char n = literal.charAt(++i);
            switch (n) {
                case '"': sb.append('"'); break;
                case '\\': sb.append('\\'); break;
                case '/': sb.append('/'); break;
                case 'b': sb.append('\b'); break;
                case 'f': sb.append('\f'); break;
                case 'n': sb.append('\n'); break;
                case 'r': sb.append('\r'); break;
                case 't': sb.append('\t'); break;
                case 'u': sb.append((char) Integer.parseInt(literal.substring(i + 1, i + 5), 16)); i += 4; break;
                default: throw new IllegalArgumentException("bad escape at " + i + ": " + literal);
            }
        }
        return sb.toString();
    }
}
