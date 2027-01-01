// A photograph of a room that does not exist. The only light worth looking at comes out of the projectors, and what
// they throw is the very picture that the program under test has sent: `shown0` and `shown1`.
//
// Light goes from the lens to a surface and from there to the camera. A second bounce is one even glow. People and
// furniture are distance fields, the room is a box, and the staff comes ready drawn from its meshes (`body`, `skin`).

#define PEOPLE 3
#define BLOCKS 20

uniform vec3 eye, right, down, ahead;  // the camera; right and down already hold half its field
uniform vec3 low, high;                // the room
uniform vec3 paint;                    // of its walls
uniform float lamp;                    // light that is there anyway
uniform float haze;                    // share of the light that a metre of air scatters, so that a beam can be seen
uniform float exposure, soft;
uniform int people;
uniform vec4 head[PEOPLE];             // middle between the eyes, and the eyes' height above the floor
uniform vec3 face[PEOPLE];             // the way they look
uniform vec4 gait[PEOPLE];             // body's direction in the plane (x, y), phase of the step, length of the step
uniform vec3 cloth[PEOPLE];
uniform int looker;                    // the person whose eyes this camera is, or -1. The camera does not see them from
                                       // within their own head, but the light does not pass through them
uniform int blocks;                    // furniture: rounded boxes
uniform vec3 block_at[BLOCKS], block_half[BLOCKS], block_tone[BLOCKS];
uniform float block_round[BLOCKS];
uniform int lights;
uniform vec4 beam[6];                  // three rows each: a place in the room to the picture, 0 to 1, and its depth
uniform vec3 lens[2];
uniform vec4 pane[2];                  // light starts on the far side of this plane: a mirror, or nothing
uniform vec3 power[2];                 // light on a square metre, one metre in front of the lens
uniform vec3 glow[2];                  // mean colour of the picture, in light
uniform vec3 screen_at;                // about where the pictures lie, for the even glow
uniform sampler2D shown0, shown1;
uniform sampler2D body, skin;          // place and kind; normal
uniform bool meshes;
uniform float edges;                   // a film lamp behind the staff, and only for it

in vec2 at;  // -1 to 1, y down
out vec4 colour;

const float FAR = 1e9;
int skip = -1;  // while the camera looks: the person it looks out of

float ellipsoid(vec3 p, vec3 r) {
    float a = length(p / r), b = length(p / (r * r));
    return a * (a - 1.0) / max(b, 1e-6);
}
float stick(vec3 p, vec3 a, vec3 b, float r0, float r1) {
    vec3 q = p - a, d = b - a;
    float h = clamp(dot(q, d) / dot(d, d), 0.0, 1.0);
    return length(q - h * d) - mix(r0, r1, h);
}
float slab(vec3 p, vec3 half_, float r) {
    vec3 q = abs(p) - half_ + r;
    return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - r;
}
float melt(float a, float b, float k) {
    float h = max(k - abs(a - b), 0.0) / k;
    return min(a, b) - 0.25 * h * h * k;
}

// One person of 1.74 m, scaled. Returns the distance; `part` tells what is there: 1 skin, 2 hair, 3 cloth, 4 trousers,
// 5 shoes, 6 white of an eye, 7 iris.
float person(int n, vec3 p, out int part) {
    part = 3;
    float s = head[n].w / 1.62;
    vec3 q = (p - head[n].xyz) / s;
    float outer = max(length(q.xy) - 0.62, max(q.z - 0.18, -1.66 - q.z));
    if (outer > 0.25) return outer * s;

    // the head turns with the look
    vec3 f = normalize(face[n]), r = normalize(cross(f, vec3(0.0, 0.0, 1.0))), u = cross(r, f);
    vec3 h = vec3(dot(q, r), dot(q, f), dot(q, u)) + vec3(0.0, 0.088, 0.0);
    float skull = ellipsoid(h - vec3(0.0, -0.012, 0.022), vec3(0.076, 0.096, 0.112));
    float jaw = ellipsoid(h - vec3(0.0, 0.026, -0.066), vec3(0.052, 0.062, 0.056));
    float nose = stick(h, vec3(0.0, 0.082, 0.008), vec3(0.0, 0.104, -0.030), 0.006, 0.012);
    float ears = ellipsoid(vec3(abs(h.x) - 0.077, h.y + 0.006, h.z + 0.012), vec3(0.010, 0.018, 0.030));
    float d = melt(melt(skull, jaw, 0.06), nose, 0.018);
    d = min(d, ears);
    float hair = max(ellipsoid(h - vec3(0.0, -0.016, 0.028), vec3(0.081, 0.100, 0.113)),
                     0.005 - dot(h.yz, vec2(-0.744, 0.667)));  // from the forehead down to the neck
    float eyes = length(vec3(abs(h.x) - 0.0315, h.y - 0.0735, h.z)) - 0.0135;
    part = 1;
    if (hair < d) { d = hair; part = 2; }
    if (eyes < d) {
        d = eyes;
        part = length(vec2(abs(h.x) - 0.0315, h.z)) < 0.0062 ? 7 : 6;
    }

    // the body stands or walks along its own way
    vec2 w = gait[n].xy;
    vec3 c = q + 0.088 * vec3(f.xy, 0.0);  // from the middle of the head
    vec3 b = vec3(c.x * w.y - c.y * w.x, dot(c.xy, w), c.z + 1.62);
    float swing = sin(gait[n].z), step_ = gait[n].w;
    float neck = stick(b, vec3(0.0, -0.022, 1.40), vec3(0.0, 0.0, 1.55), 0.052, 0.050);
    if (neck < d) { d = neck; part = 1; }
    float shirt = ellipsoid(b - vec3(0.0, -0.015, 1.235), vec3(0.172, 0.112, 0.215));
    shirt = melt(shirt, stick(b, vec3(-0.150, -0.020, 1.372), vec3(0.150, -0.020, 1.372), 0.058, 0.058), 0.07);
    shirt = melt(shirt, ellipsoid(b - vec3(0.0, -0.010, 1.03), vec3(0.150, 0.108, 0.200)), 0.08);
    float hands = FAR, legs = ellipsoid(b - vec3(0.0, -0.015, 0.93), vec3(0.158, 0.116, 0.120)), shoes = FAR;
    for (int k = -1; k <= 1; k += 2) {
        float side = float(k), a = side * swing * step_;
        vec3 elbow = vec3(side * 0.232, -0.02 - 0.30 * a, 1.10), hand = elbow + vec3(side * 0.004, 0.05 - 0.36 * a, -0.235);
        shirt = melt(shirt, stick(b, vec3(side * 0.192, -0.02, 1.362), elbow, 0.050, 0.040), 0.03);
        shirt = min(shirt, stick(b, elbow, mix(elbow, hand, 0.92), 0.040, 0.031));
        hands = min(hands, ellipsoid(b - hand - vec3(0.0, 0.0, -0.045), vec3(0.022, 0.038, 0.062)));
        float lift = max(0.0, -side * cos(gait[n].z)) * step_;
        vec3 hip = vec3(side * 0.085, -0.01, 0.90), knee = vec3(side * 0.092, 0.34 * a + 0.10 * lift, 0.49);
        vec3 foot = vec3(side * 0.095, 0.62 * a - 0.16 * lift, 0.085 + 0.09 * lift);
        legs = melt(legs, stick(b, hip, knee, 0.078, 0.056), 0.05);
        legs = melt(legs, stick(b, knee, foot, 0.056, 0.042), 0.02);
        shoes = min(shoes, stick(b, foot + vec3(0.0, -0.02, -0.045), foot + vec3(side * 0.012, 0.135, -0.050),
                                 0.040, 0.034));
    }
    if (shirt < d) { d = shirt; part = 3; }
    if (legs < d) { d = legs; part = 4; }
    if (hands < d) { d = hands; part = 1; }
    if (shoes < d) { d = shoes; part = 5; }
    return d * s * 0.9;
}

float things(vec3 p, out int who, out int part) {  // who: a person, or 100 and more for furniture
    float d = FAR;
    who = -1;
    part = 0;
    for (int n = 0; n < people; n++) {
        if (n == skip) continue;
        int what;
        float one = person(n, p, what);
        if (one < d) { d = one; who = n; part = what; }
    }
    for (int k = 0; k < blocks; k++) {
        float one = slab(p - block_at[k], block_half[k], block_round[k]);
        if (one < d) { d = one; who = 100 + k; }
    }
    return d;
}
float things(vec3 p) {
    int a, b;
    return things(p, a, b);
}

// 0 in the shadow of a person or a piece of furniture
float reaches(vec3 p, int lamp_, int steps) {
    vec3 source = lens[lamp_], way = source - p;
    float before = dot(pane[lamp_], vec4(p, 1.0)), behind = dot(pane[lamp_], vec4(source, 1.0));
    if (behind < 0.0) way *= before / (before - behind);  // as far as the glass
    float far = length(way), t = 0.03, open = 1.0;
    way /= far;
    for (int k = 0; k < steps && t < far - 0.10; k++) {
        float d = things(p + t * way);
        if (d < 0.0015) return 0.0;
        open = min(open, 220.0 * d / max(t, 0.2));
        t += max(d, 0.006);
    }
    return clamp(open, 0.0, 1.0);
}

vec3 slide(int k, vec2 q, float lod) { return k == 0 ? textureLod(shown0, q, lod).rgb : textureLod(shown1, q, lod).rgb; }

// What lens k throws at a place, before it meets a surface: light on a square metre that faces the lens.
vec3 thrown(int k, vec3 p, float lod, out bool inside) {
    vec4 q = vec4(p, 1.0);
    float w = dot(beam[3 * k + 2], q);
    vec2 s = vec2(dot(beam[3 * k], q), dot(beam[3 * k + 1], q)) / w;
    inside = w > 0.02 && all(greaterThan(s, vec2(0.0))) && all(lessThan(s, vec2(1.0)));
    inside = inside && dot(pane[k], q) > 0.0;
    if (!inside) return vec3(0.0);
    float r = distance(p, lens[k]), c = w / r;  // a projector lights an even wall evenly, so its edges are brighter
    return power[k] * slide(k, s, lod) / (r * r * c * c * c);
}

vec3 lit(vec3 p, vec3 n, float lod) {
    vec3 total = vec3(0.0);
    for (int k = 0; k < lights; k++) {
        float slant = dot(n, normalize(lens[k] - p));
        bool inside;
        vec3 got = thrown(k, p, lod, inside);
        if (inside && slant > 0.0) total += got * slant * reaches(p + 0.004 * n, k, 48);
        vec3 back = screen_at - p;
        total += power[k] * glow[k] * 0.05 * (0.55 + 0.45 * dot(n, normalize(back))) / (1.0 + dot(back, back) * 0.35);
    }
    return total;
}

float closeness(vec3 p, vec3 n) {  // corners are darker
    float a = 1.0;
    for (int k = 1; k <= 4; k++) {
        float d = 0.07 * float(k);
        a -= (d - min(d, things(p + d * n))) * 1.6 / float(k + 1);
    }
    vec3 q = min(p - low, high - p);
    float near = min(max(min(q.x, q.y), min(max(q.x, q.y), q.z)), 0.5);
    return clamp(a, 0.25, 1.0) * mix(0.72, 1.0, smoothstep(0.0, 0.5, near));
}

float hash(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
float noise(float x) { return fract(sin(x * 91.17) * 4375.85); }

vec3 boards(vec3 p) {  // an oak floor
    float row = floor(p.x / 0.14), along = p.y / 1.3 + noise(row) * 7.0, one = noise(row * 17.0 + floor(along));
    vec2 edge = abs(fract(vec2(p.x / 0.14, along)) - 0.5);
    float gap = smoothstep(0.5, 0.485, edge.x) * smoothstep(0.5, 0.4985, edge.y);
    float grain = 0.5 + 0.5 * sin(130.0 * p.x + 5.0 * sin(3.1 * p.y + 9.0 * one) + 40.0 * one);
    return vec3(0.27, 0.165, 0.095) * (0.72 + 0.38 * one + 0.10 * grain) * mix(0.35, 1.0, gap);
}

vec3 surroundings(vec3 way) {  // what a shiny part of the staff mirrors
    float up = 0.5 + 0.5 * way.z;
    vec3 out_ = mix(vec3(0.05, 0.035, 0.025), vec3(0.32, 0.33, 0.36), up * up);
    out_ += vec3(1.0, 0.95, 0.85) * smoothstep(0.90, 0.97, way.z) + vec3(0.5) * smoothstep(0.86, 0.96, dot(way, normalize(vec3(0.7, -0.6, 0.35))));
    vec3 g = vec3(0.0);
    for (int k = 0; k < lights; k++) g += power[k] * glow[k];
    return lamp * 9.0 * out_ + 0.10 * g * (0.4 + 0.6 * max(0.0, dot(way, normalize(screen_at - eye))));
}

void main() {
    vec3 ray = normalize(ahead + at.x * right + at.y * down);
    vec3 away = 1.0 / ray, a = (low - eye) * away, b = (high - eye) * away, c = max(a, b);
    float wall = min(c.x, min(c.y, c.z));

    vec4 mesh = vec4(0.0);
    float t_mesh = FAR;
    if (meshes) {
        mesh = texture(body, vec2(0.5 + 0.5 * at.x, 0.5 - 0.5 * at.y));
        if (mesh.w > 0.0) t_mesh = distance(mesh.xyz, eye);
    }
    float end = min(wall, t_mesh), t = 0.05;
    skip = looker;
    int who = -1, part = 0;
    bool hit = false;
    for (int k = 0; k < 110 && t < end; k++) {
        float d = things(eye + t * ray, who, part);
        if (d < 0.0004 * t + 0.0002) { hit = true; break; }
        t += d;
    }
    vec3 p, n, tone;
    float shine = 0.0;
    if (hit) {
        p = eye + t * ray;
        vec2 e = vec2(1.0, -1.0) * 0.0007;
        n = normalize(e.xyy * things(p + e.xyy) + e.yyx * things(p + e.yyx) + e.yxy * things(p + e.yxy)
                      + e.xxx * things(p + e.xxx));
        if (who >= 100) tone = block_tone[who - 100];
        else tone = part == 1 ? vec3(0.62, 0.42, 0.31) : part == 2 ? vec3(0.055, 0.037, 0.028) : part == 3 ? cloth[who]
                  : part == 4 ? vec3(0.062, 0.070, 0.095) : part == 5 ? vec3(0.03) : part == 6 ? vec3(0.80) : vec3(0.05, 0.08, 0.10);
    } else if (t_mesh < wall) {
        t = t_mesh;
        p = mesh.xyz;
        n = normalize(texture(skin, vec2(0.5 + 0.5 * at.x, 0.5 - 0.5 * at.y)).xyz);
        if (dot(n, ray) > 0.0) n = -n;
        int kind = int(mesh.w + 0.5);  // 1 black nylon, 2 aluminium, 3 steel, 4 light nylon, 5 mirror, 6 red, 7 carbon
        tone = kind == 1 ? vec3(0.045) : kind == 2 ? vec3(0.42, 0.44, 0.47) : kind == 3 ? vec3(0.55, 0.56, 0.58)
             : kind == 4 ? vec3(0.50, 0.51, 0.53) : kind == 5 ? vec3(0.92, 0.94, 0.96) : kind == 6 ? vec3(0.55, 0.03, 0.02)
             : vec3(0.022, 0.023, 0.026);
        shine = kind == 5 ? 1.0 : kind == 2 || kind == 3 ? 0.65 : kind == 7 ? 0.10 : 0.04;
    } else {
        t = wall;
        p = eye + t * ray;
        vec3 side = step(c.xyz, vec3(wall + 1e-5));
        n = side.x > 0.0 ? vec3(-sign(ray.x), 0.0, 0.0) : side.y > 0.0 ? vec3(0.0, -sign(ray.y), 0.0) : vec3(0.0, 0.0, -sign(ray.z));
        tone = paint;
        if (n.z > 0.5) tone = boards(p);
        else if (n.z < -0.5) tone = vec3(0.70);
        else if (p.z < low.z + 0.09) tone = vec3(0.62) * smoothstep(0.0, 0.006, abs(p.z - low.z - 0.088));
    }
    skip = -1;  // from here on it is light that travels, and it meets everybody
    float lod = max(0.0, log2(max(1.0, t * length(right) * 0.9)) - 1.0);
    vec3 light = lamp * closeness(p, n) * (0.62 + 0.38 * n.z) * vec3(1.0, 0.94, 0.86) + lit(p, n, 0.0 * lod);
    if (shine > 0.0) {
        vec3 r = normalize(right), u = -normalize(down);
        light += edges * (max(0.0, dot(n, normalize(0.45 * ahead - 0.85 * r + 0.3 * u))) * vec3(0.75, 0.87, 1.0)
                          + 0.8 * max(0.0, dot(n, normalize(0.35 * ahead + 0.9 * r + 0.4 * u))) * vec3(1.0, 0.88, 0.72)
                          + 0.22 * max(0.0, dot(n, normalize(-ahead - 0.5 * r + 0.8 * u))));
    }
    vec3 seen = tone * light;
    if (shine > 0.0) {
        float edge = pow(1.0 - max(0.0, dot(-ray, n)), 5.0);
        seen = mix(seen, tone * surroundings(reflect(ray, n)), mix(shine, 1.0, edge * 0.6));
    } else if (hit && who < 100 && part >= 6) {
        seen += 0.25 * lamp * pow(max(0.0, dot(reflect(ray, n), normalize(vec3(0.3, -0.5, 0.8)))), 40.0);
    }

    if (haze > 0.0) {
        const int STEPS = 40;
        float dt = t / float(STEPS), start = hash(gl_FragCoord.xy);
        vec3 air = vec3(0.0);
        for (int k = 0; k < STEPS; k++) {
            vec3 q = eye + (float(k) + start) * dt * ray;
            for (int m = 0; m < lights; m++) {
                bool inside;
                vec3 got = thrown(m, q, 2.0, inside);
                if (!inside || dot(got, vec3(1.0)) < 1e-5) continue;
                float turn = dot(ray, normalize(q - lens[m]));  // haze throws most of the light onward
                float phase = 0.35 + 0.65 * pow(max(0.0, 0.5 - 0.5 * turn), 3.0);
                air += got * phase * reaches(q, m, 16);
            }
        }
        seen += haze * dt * air;
    }
    seen *= exposure;
    seen = seen / (1.0 + soft * seen) * (1.0 + 0.43 * soft);  // a soft end for the brightest spots
    colour = vec4(pow(clamp(seen, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
}
