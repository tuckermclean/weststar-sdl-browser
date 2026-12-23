/* Authored absolute lengths enter device coordinates once, before
 * inheritance. Font, viewport and percentage terms have their own basis. */
static ns_css_value *reading_cow_value(ns_css_value **slot);

void m35_set_reading_scale(int percent)
{
    reading_scale = percent / 100.0;
}

double m35_reading_scale(void)
{
    return reading_scale;
}

static gboolean reading_scales_value(const ns_css_value *value, int prop)
{
    switch (value->kind) {
    case NS_CSS_V_LENGTH:
        return value->u.length.unit == NS_CSS_UNIT_PX ||
               (prop == NS_CSS_FONT_SIZE && value->u.length.unit == NS_CSS_UNIT_NUMBER);
    case NS_CSS_V_SIZE:
        return (!value->u.size.w_auto && value->u.size.w_unit == NS_CSS_UNIT_PX) ||
               (!value->u.size.h_auto && value->u.size.h_unit == NS_CSS_UNIT_PX);
    case NS_CSS_V_CALC:
    case NS_CSS_V_SHADOW:
    case NS_CSS_V_RECT:
        return TRUE;
    default:
        return FALSE;
    }
}

static double reading_scaled_calc_px(double px, double vw, double vh,
                                     double vmin, double vmax, double w, double h)
{
    double viewport = viewport_coeff_px(vw, vh, vmin, vmax, w, h);
    return (px - viewport) * reading_scale + viewport;
}

static void reading_scale_value(ns_css_value *value)
{
    switch (value->kind) {
    case NS_CSS_V_LENGTH:
        value->u.length.v *= reading_scale;
        break;
    case NS_CSS_V_SIZE:
        if (!value->u.size.w_auto && value->u.size.w_unit == NS_CSS_UNIT_PX)
            value->u.size.w *= reading_scale;
        if (!value->u.size.h_auto && value->u.size.h_unit == NS_CSS_UNIT_PX)
            value->u.size.h *= reading_scale;
        break;
    case NS_CSS_V_CALC: {
        ns_css_calc_payload *calc = value->u.calc;
        double w = calc->parsed_vw, h = calc->parsed_vh;
        calc->px = reading_scaled_calc_px(calc->px, calc->vw, calc->vh,
                                           calc->vmin, calc->vmax, w, h);
        for (unsigned i = 0; i < calc->n_args; i++) {
            calc->args[i].px = reading_scaled_calc_px(calc->args[i].px,
                calc->args[i].vw, calc->args[i].vh,
                calc->args[i].vmin, calc->args[i].vmax, w, h);
        }
        break;
    }
    case NS_CSS_V_SHADOW:
        for (int i = 0; i < value->u.shadow->n; i++) {
            ns_css_shadow *shadow = &value->u.shadow->s[i];
            shadow->x *= reading_scale;
            shadow->y *= reading_scale;
            shadow->blur *= reading_scale;
            shadow->spread *= reading_scale;
        }
        break;
    case NS_CSS_V_RECT:
        for (unsigned i = 0; i < 4; i++)
            if (!value->u.rect.is_auto[i] && value->u.rect.unit[i] == NS_CSS_UNIT_PX)
                value->u.rect.v[i] *= reading_scale;
        break;
    default:
        break;
    }
}

static void reading_scale_declaration(ns_style *style, int prop)
{
    if (reading_scale == 1) return;
    const ns_css_value *layer = ns_style_get(style, prop);
    for (; layer && !reading_scales_value(layer, prop); layer = layer->next_layer) {}
    if (!layer) return;
    for (ns_css_value **slot = m09_style_write_slot(style, prop); *slot; ) {
        ns_css_value *value = reading_cow_value(slot);
        if (reading_scales_value(value, prop)) reading_scale_value(value);
        slot = &value->next_layer;
    }
}
