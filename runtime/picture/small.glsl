// The finished picture, small, for a second look by the processor. red: the brightest pixel of each cell. green: the
// darkest pixel of the edge strip in it. alpha: which picture it is, or 0 if its pixels do not agree about that.
uniform sampler2D shown;
out vec4 light;

void main() {
    int cell = int(order[RASTER].z), strip = int(order[ALSO].w), wide = int(order[RASTER].x);
    ivec2 first = ivec2(gl_FragCoord.xy) * cell;
    float most = 0.0, least = 1.0, stamp = 1.0, other = 0.0;
    for (int y = 0; y < cell; y++) {
        for (int x = 0; x < cell; x++) {
            vec4 pixel = texelFetch(shown, first + ivec2(x, y), 0);
            float bright = max(pixel.r, max(pixel.g, pixel.b));
            most = max(most, bright);
            stamp = min(stamp, pixel.a);
            other = max(other, pixel.a);
            if (first.x + x < strip || first.x + x >= wide - strip) least = min(least, bright);
        }
    }
    light = vec4(most, least, 0.0, stamp == other ? stamp : 0.0);
}
