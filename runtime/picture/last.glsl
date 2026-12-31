// The picture that is shown: the scene, and the strip for the photodiodes, where the mask lets them.
// The strip is at the left end of a line, or at the right end if the left has to stay dark.
uniform sampler2D scene;
uniform sampler2D mask;
out vec4 light;

vec2 may(ivec2 cell) {  // a mask that was made for another picture lets nothing through
    vec4 m = texelFetch(mask, cell, 0);
    return abs(m.b - order[ALSO].z / 255.0) < 0.001 ? step(vec2(0.5), m.rg) : vec2(0.0);
}

void main() {
    ivec2 at = ivec2(gl_FragCoord.xy);
    int cell = int(order[RASTER].z), strip = int(order[ALSO].w), wide = int(order[RASTER].x);
    vec2 here = may(at / cell);
    vec3 seen = order[DETAIL].x == 1.0 ? texelFetch(scene, at, 0).rgb : texture(scene, gl_FragCoord.xy / order[RASTER].xy).rgb;
    vec3 colour = clamp(seen, 0.0, 1.0) * here.g;
    if (at.x < strip || (at.x >= wide - strip && may(ivec2(0, at.y / cell)).r < 0.5)) colour = vec3(1.0);
    light = vec4(colour * here.r, order[ALSO].z / 255.0);
}
