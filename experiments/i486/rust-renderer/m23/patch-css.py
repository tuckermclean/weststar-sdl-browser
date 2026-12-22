"""Use the existing typed CSS math evaluator for <ratio> operands."""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b)
# Only ratio operands may consume math functions; leave the slash as a
# separator, never split at division inside a nested calculation.
anchor='static ns_css_value *parse_value_for(ns_css_prop prop, const char *text);'
rep(anchor, '''static gboolean
m23_ratio_operand(const char **pp, const char *end, double *out)
{
    const char *p = *pp;
    const char *fn = p;
    while (fn < end && (g_ascii_isalpha(*fn) || *fn == '-' || *fn == '_')) fn++;
    const char *stop = NULL;
    double n;
    if (fn > p && fn < end && *fn == '(') {
        if (ns_getenv("M23_NO_RATIO_CALC")) return FALSE;
        const char *close = match_close_paren(fn + 1, end);
        if (!close) return FALSE;
        char *operand = g_strndup(p, close + 1 - p);
        gboolean ok = calc_eval_number(operand, &n);
        g_free(operand);
        if (!ok) return FALSE;
        stop = close + 1;
    } else {
        char *parsed = NULL;
        n = g_ascii_strtod(p, &parsed);
        stop = parsed;
    }
    if (!stop || stop == p || stop > end || n < 0 || !isfinite(n))
        return FALSE;
    *pp = stop;
    *out = n;
    return TRUE;
}
''' + anchor)
rep('''            char *ea = NULL;
            a = g_ascii_strtod(rp, &ea);
            if (!ea || ea == rp || a < 0 || !isfinite(a) ||
                (ea < rend && !ns_is_ascii_ws(*ea) && *ea != '/')) { bad = TRUE; break; }
            rp = ea;''',
'''            if (!m23_ratio_operand(&rp, rend, &a) ||
                (rp < rend && !ns_is_ascii_ws(*rp) && *rp != '/')) { bad = TRUE; break; }''')
rep('''                char *eb = NULL;
                b = g_ascii_strtod(rp, &eb);
                if (!eb || eb == rp || b < 0 || !isfinite(b) ||
                    (eb < rend && !ns_is_ascii_ws(*eb))) { bad = TRUE; break; }
                rp = eb;''',
'''                if (!m23_ratio_operand(&rp, rend, &b) ||
                    (rp < rend && !ns_is_ascii_ws(*rp))) { bad = TRUE; break; }''')
p.write_text(s)
