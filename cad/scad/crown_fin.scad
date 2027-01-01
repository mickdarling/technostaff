// Crown fin: one of three thin posts that carry the deck, and that the light passes.
//
// A post held at both ends bends most at its ends and not at all near its middle. So its inner edge is hollow: where
// the light goes past, little of it is left to throw a shadow. Painted matt black. Its two hollow edges are drawn as
// the laser cuts them; round them by hand, like the outer one. The fourth fin carries the cables: crown_cable_fin.scad.
include <fin_blank.scad>

module crown_fin() { fin_blank(oc_waist); }

crown_fin();
