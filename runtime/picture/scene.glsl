// The hall behind the wall. For each pixel: where its light lands, whose eyes that place is drawn for, and what those
// eyes would see through it. Heads are not its business. The same sums in Python: exact.py.
out vec4 light;

float angle(vec3 a, vec3 b) {  // between two directions. Right to 0.001 degrees up to 65 degrees, and that is enough
    vec3 gap = a - b;
    float c = dot(gap, gap);
    return sqrt(c) * (1.0 + c * (1.0 / 24.0 + c * (3.0 / 640.0 + c * (5.0 / 7168.0 + c * (35.0 / 294912.0
        + c * 63.0 / 2883584.0)))));
}

vec3 lines(vec3 colour, vec2 at, float soft) {  // a grid of thin bright lines, half a metre apart
    vec2 off = 0.5 * abs(fract(2.0 * at + 0.5) - 0.5);
    vec2 on = 1.0 - smoothstep(vec2(0.008), vec2(0.008 + soft), off);
    return mix(colour, vec3(0.55, 0.85, 1.0), max(on.x, on.y));
}

// What is seen through place ``at`` of a window of this size, when a metre further in is ``m`` further along.
vec3 hall(vec2 at, vec2 m, vec2 size) {
    vec2 p = vec2(at.x - 0.5 * size.x, at.y);
    float side = 0.5 * size.x;
    m = mix(m, vec2(1e-6), lessThan(abs(m), vec2(1e-6)));
    float tx = ((m.x > 0.0 ? side : -side) - p.x) / m.x, ty = ((m.y > 0.0 ? size.y : 0.0) - p.y) / m.y;
    float t = min(DEPTH, min(tx, ty));
    vec2 q = p + t * m;
    float soft = 0.008 + 0.004 * t;
    vec3 colour;
    if (DEPTH <= min(tx, ty)) {  // the far end: an evening sky with a sun
        colour = mix(vec3(0.95, 0.55, 0.25), vec3(0.12, 0.18, 0.42), clamp(q.y / size.y, 0.0, 1.0));
        float sun = distance(q, vec2(-0.3 * side, 0.6 * size.y));
        colour = mix(vec3(1.0, 0.92, 0.7), colour, smoothstep(0.30, 0.33, sun));
    } else if (tx < ty) {
        colour = lines(vec3(0.16, 0.24, 0.34), vec2(t, q.y), soft);
    } else {
        colour = lines(m.y > 0.0 ? vec3(0.10, 0.12, 0.22) : vec3(0.36, 0.24, 0.16), vec2(t, q.x), soft);
    }
    // Three posts on the floor. Each: place as a share of half the width, distance, half the thickness, share of height
    const vec4 posts[3] = vec4[3](vec4(-0.55, 0.9, 0.12, 0.75), vec4(0.45, 1.9, 0.15, 0.55), vec4(0.05, 3.1, 0.2, 0.9));
    for (int k = 0; k < 3; k++) {
        vec4 post = posts[k];
        vec2 x = (vec2(post.x * side) + vec2(-post.z, post.z) - p.x) / m.x;
        float top = (post.w * size.y - p.y) / m.y;  // where the view passes the height of the post's top
        float face = max(post.y - post.z, min(x.x, x.y)), back = min(post.y + post.z, max(x.x, x.y));
        bool from_above = false;
        if (m.y > 0.0) {
            back = min(back, top);
        } else if (top > face) {
            face = top;
            from_above = true;
        }
        if (face < back && face < t) {
            t = face;
            colour = vec3(0.85, 0.30, 0.22) * (from_above ? 1.15 : face > post.y - post.z ? 0.6 : 1.0);
        }
    }
    return colour * (1.0 - 0.10 * t);
}

void main() {
    vec3 c = vec3((gl_FragCoord.xy * order[DETAIL].x - order[LENS].xy) * order[LENS].zw, 1.0);
    float way = length(c), nearest = 1e9;
    int many = int(order[ALSO].x), here = -1;
    vec2 at = vec2(0.0);
    // Turn 0 finds how far the nearest wall is. Turn 1 takes the first in the list that is as near, within 5 cm.
    for (int turn = 0; turn < min(many, 2); turn++) {
        for (int k = 0; k < many; k++) {
            int base = SURFACE + SURFACE_ROWS * k;
            vec4 v = order[base + 1], w = order[base + 2];
            float near = dot(w.xyz, c);
            vec2 spot = vec2(dot(order[base].xyz, c), dot(v.xyz, c));
            bool on_it = near > 0.0 && spot.x >= 0.0 && spot.y >= 0.0 && spot.x <= v.w * near && spot.y <= w.w * near;
            if (!on_it || (turn == 1 && way >= (nearest + 0.05) * near)) continue;
            here = k;
            at = spot / near;
            if (turn == 1) break;
            nearest = min(nearest, way / near);
        }
    }
    light = vec4(0.0, 0.0, 0.0, 1.0);
    if (here < 0) return;
    int base = SURFACE + SURFACE_ROWS * here;
    vec4 corner = order[base + 3], right = order[base + 4], up = order[base + 5], one = order[base + 6];
    vec3 x = corner.xyz + at.x * right.xyz + at.y * up.xyz, eye = one.xyz;
    float share = one.w;
    int rule = int(right.w);
    bool drawn = rule == ALWAYS;
    if (rule != NOBODY && !drawn) {
        float first = 9.0, second = 9.0;
        int people = int(order[ALSO].y);
        for (int k = 0; k < people; k++) {
            vec3 own = order[VIEWER + 2 * k].xyz;
            float a = angle(normalize(x - own), order[VIEWER + 2 * k + 1].xyz);
            if (a > LIMIT) continue;
            drawn = true;
            if (rule == ONE) break;
            if (a < first) {
                second = first;
                first = a;
                eye = own;
            } else {
                second = min(second, a);
            }
            if (rule == LOCK) break;
        }
        if (rule == SPLIT) share = smoothstep(0.0, max(1e-6, min(SEAM, LIMIT - first)), second - first);
        if (rule == LOCK) share = 1.0;
    }
    if (!drawn) {
        light = vec4(vec3(corner.w), 1.0);
        return;
    }
    vec3 from = x - eye;
    float before = max(0.05, -dot(from, order[base + 7].xyz));
    vec2 m = share / before * vec2(dot(from, right.xyz), dot(from, up.xyz));
    vec2 size = vec2(order[base + 1].w, order[base + 2].w);
    light = vec4(clamp(hall(at, m, size), 0.0, 1.0) * up.w, 1.0);
}
