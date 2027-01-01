// May light go there? One answer for each cell of the picture, for the light through its middle and a little round it.
// red: 1 if the edge strip may be lit here. green: 1 if the scene may. blue: which picture this mask was made for.
out vec4 light;

vec2 slope(vec2 pixel) { return (pixel - order[LENS].xy) * order[LENS].zw; }

bool blocked(int k, vec3 p, vec3 d) {  // by a round part of the staff, or by a fin, within 5 m
    vec4 a = order[BLOCKER + 3 * k];
    vec2 b = order[BLOCKER + 3 * k + 1].xy;
    float low = 0.0, high = 5.0;
    if (a.x < 0.5) {
        vec2 o = p.xy - a.yz;
        float s = max(1e-12, dot(d.xy, d.xy)), h = dot(o, d.xy), root = h * h - s * (dot(o, o) - a.w * a.w);
        if (root <= 0.0) return false;
        root = sqrt(root);
        float way = abs(d.z) < 1e-9 ? 1e-9 : d.z;
        vec2 t = (b - p.z) / way;
        low = max(low, max((-h - root) / s, min(t.x, t.y)));
        high = min(high, min((root - h) / s, max(t.x, t.y)));
    } else {
        vec2 at = vec2(p.x * a.y + p.y * a.z, p.y * a.y - p.x * a.z);
        vec2 way = vec2(d.x * a.y + d.y * a.z, d.y * a.y - d.x * a.z);
        way = mix(way, vec2(1e-9), lessThan(abs(way), vec2(1e-9)));
        vec4 hollow = order[BLOCKER + 3 * k + 2];  // sim/staff.py, Plate.begins
        if (hollow.x > 0.0) {
            float up = p.z + (b.y - 0.5 * hollow.x - at.x) / way.x * d.z - hollow.y;
            up /= (up > 0.0 ? hollow.w : hollow.z) - hollow.y;
            b.x = max(b.x, b.y - hollow.x - (b.y - b.x - hollow.x) * up * up);
        }
        vec2 s = (b - at.x) / way.x, t = (vec2(-a.w, a.w) - at.y) / way.y;
        low = max(low, max(min(s.x, s.y), min(t.x, t.y)));
        high = min(high, min(max(s.x, s.y), max(t.x, t.y)));
    }
    return low < high;
}

float to_mirror(vec3 d) {  // how far along d the mirror is, from where the light seems to start. -1 if it misses
    vec4 normal = order[MIRROR + 1];
    float closing = dot(d, normal.xyz);
    if (closing <= 1e-7) return -1.0;
    vec4 middle = order[MIRROR];
    float t = dot(middle.xyz - order[STAFF].xyz, normal.xyz) / closing;
    vec3 rel = order[STAFF].xyz + t * d - middle.xyz;
    vec4 along = order[MIRROR + 2], over = order[MIRROR + 3];
    vec2 off = abs(vec2(dot(rel, along.xyz) - middle.w, dot(rel, over.xyz)));
    return off.x <= normal.w && off.y <= along.w && off.x + off.y <= over.w ? t : -1.0;
}

vec3 own_way(vec2 pixel) {  // the light's direction in the staff's frame
    vec2 c = slope(pixel);
    return normalize(c.x * order[STAFF + 1].xyz + c.y * order[STAFF + 2].xyz + order[STAFF + 3].xyz);
}

bool leaves(vec2 pixel) {  // off the mirror and past the staff's own parts
    vec3 d = own_way(pixel);
    float t = to_mirror(d);
    if (t <= 0.0) return false;
    vec3 p = order[STAFF].xyz + t * d;
    int many = int(order[MANY].z);
    for (int k = 0; k < many; k++) if (blocked(k, p, d)) return false;
    return true;
}

float apart(vec3 p, vec3 way, vec3 a, vec3 b) {  // squared: from the light's path p + way to the line from a to b
    vec3 line = b - a, r = p - a;
    float aa = dot(way, way), e = dot(line, line), c = dot(way, r), f = dot(line, r), s, t;
    if (e <= 1e-9) {
        t = 0.0;
        s = clamp(-c / aa, 0.0, 1.0);
    } else {
        float g = dot(way, line), below = aa * e - g * g;
        s = below > 1e-6 * aa * e ? clamp((g * f - c * e) / below, 0.0, 1.0) : 0.0;
        t = (g * s + f) / e;
        if (t < 0.0) {
            t = 0.0;
            s = clamp(-c / aa, 0.0, 1.0);
        } else if (t > 1.0) {
            t = 1.0;
            s = clamp((g - c) / aa, 0.0, 1.0);
        }
    }
    vec3 gap = r + s * way - t * line;
    return dot(gap, gap);
}

bool at_a_head(vec2 pixel) {
    vec2 c = slope(pixel);
    vec3 d = normalize(c.x * order[ROOM + 1].xyz + c.y * order[ROOM + 2].xyz + order[ROOM + 3].xyz);
    vec3 p = order[ROOM].xyz + max(0.0, to_mirror(own_way(pixel))) * d;
    int many = int(order[MANY].x);
    for (int k = 0; k < many; k++) {
        vec4 near = order[ZONE + 2 * k];
        if (apart(p, order[RASTER].w * d, near.xyz, order[ZONE + 2 * k + 1].xyz) < near.w * near.w) return true;
    }
    many = int(order[MANY].y);
    for (int k = 0; k < many; k++) {
        vec4 spot = order[SPOT + k];
        if (distance(pixel, spot.xy) < spot.z) return true;
    }
    return false;
}

bool banned(vec2 pixel, float cell) {  // does any part of the cell lie on a door, a window or a mirror?
    vec3 c = vec3(slope(pixel), 1.0);
    vec2 wide = 0.5 * cell * order[LENS].zw;
    int many = int(order[MANY].w);
    for (int k = 0; k < many; k++) {
        vec4 u = order[BAN + 3 * k], v = order[BAN + 3 * k + 1], w = order[BAN + 3 * k + 2];
        vec3 right = v.w * w.xyz - u.xyz, top = w.w * w.xyz - v.xyz;
        bool beside = dot(w.xyz, c) + dot(abs(w.xy), wide) <= 0.0 || dot(u.xyz, c) + dot(abs(u.xy), wide) <= 0.0
            || dot(v.xyz, c) + dot(abs(v.xy), wide) <= 0.0 || dot(right, c) + dot(abs(right.xy), wide) <= 0.0
            || dot(top, c) + dot(abs(top.xy), wide) <= 0.0;
        if (!beside) return true;
    }
    return false;
}

void main() {
    float cell = order[RASTER].z;
    vec2 pixel = gl_FragCoord.xy * cell, h = vec2(0.5 * cell, -0.5 * cell);
    bool out_there = leaves(pixel);
    // The strip may also be lit where all of a cell's light stays inside the crown.
    bool inside = !out_there && !leaves(pixel + h.xx) && !leaves(pixel + h.xy) && !leaves(pixel + h.yx)
        && !leaves(pixel + h.yy);
    bool free = inside || !(at_a_head(pixel) || banned(pixel, cell));
    light = vec4(free ? 1.0 : 0.0, free && out_there ? 1.0 : 0.0, order[ALSO].z / 255.0, 1.0);
}
