// ScoreBoxTicker: holds a Raspberry Pi 3B+ with the Adafruit RGB Matrix Bonnet on the back of two 64x64 P2 panels, and
// joins the two panels at the seam.  It uses the same four M3 posts as the center plate already in the tickers.
//
//   openscad -D 'part="bracket"'  -o pi-bracket.stl  pi-mount.scad
//   openscad -D 'part="clip"'     -o seam-clip.stl   pi-mount.scad
//   openscad -D 'part="gauge"'    -o hole-gauge.stl  pi-mount.scad
//   part="assembly" shows everything together (panels, Pi and bonnet are rough shapes)
//
// x = along the ticker (0 = the seam), y = up, z = away from the back of the panels.  Millimetres.
part = "assembly";

// ---- the panels' M3 posts next to the seam.  From Andrew's fit test (Dec 18): 0.57 in across the seam, 3.46 in up and down.
post_x = 0.57 * 25.4 / 2;      // 7.24 each side of the seam
post_y = 3.46 * 25.4 / 2;      // 43.94 above and below the middle
m3 = 3.5;                      // screw hole
slot = 0.8;                    // each hole is this much longer sideways, so the two panels can be pulled tight together

// ---- Raspberry Pi 3B+
pi_l = 85; pi_w = 56; pi_hole_l = 58; pi_hole_w = 49; pi_edge = 3.5;
standoff = 10;                 // height of the posts the Pi sits on
m25 = 2.1;                     // an M2.5 screw cuts its own thread in this; use 3.6 for brass heat-set inserts

// ---- the bracket
t = 4;                         // plate thickness
hx = 43;                       // half its width
hy = 51;                       // half its height
win_y = 23.5;                  // half the height of the open window: the ribbon sockets and the short ribbon live here
rail = 7;                      // width of the two side rails
$fn = 48;

module rrect(x0, y0, x1, y1, r) { hull() for (x = [x0 + r, x1 - r], y = [y0 + r, y1 - r]) translate([x, y]) circle(r); }
module m3slot() { hull() for (s = [-1, 1]) translate([s * slot, 0]) circle(d = m3); }

module bracket() {
    difference() {
        union() {
            linear_extrude(t) difference() {
                rrect(-hx, -hy, hx, hy, 5);
                rrect(-hx + rail, -win_y, hx - rail, win_y, 4);
            }
            // stiffening rims along the two outer edges
            for (s = [-1, 1]) translate([s * (hx - 1.5) - 1.5, -hy + 5, 0]) cube([3, 2 * hy - 10, t + 4]);
            // the Pi's posts, with a wide foot
            for (x = [-1, 1], y = [-1, 1]) translate([x * pi_hole_w / 2, y * pi_hole_l / 2, 0]) {
                cylinder(d = 7.5, h = t + standoff);
                translate([0, 0, t]) cylinder(d1 = 11, d2 = 7.5, h = 2);
            }
        }
        for (x = [-1, 1], y = [-1, 1]) {
            translate([x * post_x, y * post_y, -1]) linear_extrude(t + 2) m3slot();
            translate([x * pi_hole_w / 2, y * pi_hole_l / 2, t + standoff - 8.5]) cylinder(d = m25, h = 9);
        }
        // slots for zip ties: power leads and ribbon
        for (s = [-1, 1], y = [-10, 10]) translate([s * (hx - rail + 1.7) - 0.9, y - 2, -1]) cube([1.8, 4, t + 2]);
        // the seam, marked by a shallow groove top and bottom
        for (s = [-1, 1]) translate([-0.5, s * (hy - 2) - 2, t - 0.6]) cube([1, 4, 1]);
        // "UP": the Pi's USB sockets go at this end
        translate([0, 34, t - 0.6]) linear_extrude(1) text("USB END", size = 5, halign = "center", font = "Liberation Sans:style=Bold");
    }
}

// A little bar for any pair of posts across the seam: holds two panels together without the bracket.
module clip() {
    difference() {
        union() {
            linear_extrude(t) rrect(-16, -6.5, 16, 6.5, 3);
            for (s = [-1, 1]) translate([-13, s * 5.5 - 1, 0]) cube([26, 2, t + 2]);
        }
        for (x = [-1, 1]) translate([x * post_x, 0, -1]) linear_extrude(t + 2) m3slot();
        translate([-0.5, -7, t - 0.6]) cube([1, 14, 4]);
    }
}

// Thin and quick: print this first and hold it against the panels to check the four holes and the open window.
module gauge() {
    linear_extrude(0.8) difference() {
        rrect(-hx, -hy, hx, hy, 5);
        rrect(-hx + rail, -win_y, hx - rail, win_y, 4);
        for (x = [-1, 1], y = [-1, 1]) {
            translate([x * post_x, y * post_y]) m3slot();
            translate([x * pi_hole_w / 2, y * pi_hole_l / 2]) circle(d = 2.7);
        }
        for (y = [-1, 1]) rrect(-22, y * 33 - 4, 22, y * 33 + 4, 2);
    }
}

// ---------------------------------------------------------------- rough shapes for the picture
module panel() {
    color([.13, .13, .14]) translate([0, 0, -14]) difference() {
        cube([127.6, 128, 14]);
        for (x = [10, 68], y = [10, 68]) translate([x, y, 8]) cube([50, 50, 7]);
    }
    color([.05, .3, .12]) translate([3, 3, -7]) cube([122, 122, 1]);
    color([.03, .03, .03]) translate([.3, .5, -15]) cube([127, 127, 1.5]);
}
module hub() { color([.16, .16, .17]) translate([-4.5, -15, -6]) cube([9, 30, 8]); color([.75, .75, .78]) translate([-3, -13, 2]) cube([6, 26, 4]); }
module pi3() {
    color([.05, .42, .2]) linear_extrude(1.5) difference() { rrect(-pi_w / 2, -pi_edge - pi_hole_l / 2, pi_w / 2, pi_l - pi_edge - pi_hole_l / 2, 3);
        for (x = [-1, 1], y = [-1, 1]) translate([x * 24.5, y * 29]) circle(d = 2.7); }
    top = pi_l - pi_edge - pi_hole_l / 2;
    color([.78, .78, .8]) { for (x = [-19, -1]) translate([x - 6.6 + 1, top - 15, 1.5]) cube([13.2, 17, 15.5]); translate([10, top - 19, 1.5]) cube([16, 21, 13.5]); }
    color([.2, .2, .2]) translate([-pi_w / 2 + 1, -29, 1.5]) cube([5, 51, 9]);
}
module bonnet() {
    color([.1, .28, .5]) translate([0, 0, 0]) linear_extrude(1.6) rrect(-28, -32.5, 28, 32.5, 3);
    color([.14, .14, .15]) translate([4, -16, 1.6]) cube([9, 30, 9]);
    color([.1, .1, .1]) translate([-14, -32, 1.6]) cube([9, 14, 11]);
    color([.1, .5, .8]) translate([14, -31, 1.6]) cube([11, 10, 10]);
}
module assembly() {
    for (s = [-1, 1]) translate([s < 0 ? -127.8 : 0.2, -64, 0]) panel();
    for (x = [-17, 17, -111, 111]) translate([x, 0, 0]) hub();
    color([.6, .6, .63]) translate([-17, -12, 6]) cube([34, 24, 1.2]);
    color([1, .55, .1]) bracket();
    color([.75, .75, .75]) for (x = [-1, 1], y = [-1, 1]) translate([x * post_x, y * post_y, t]) cylinder(d = 5.6, h = 2);
    translate([0, 0, t + standoff]) { pi3(); translate([0, 0, 12.5]) bonnet(); }
}

if (part == "bracket") bracket();
if (part == "clip") clip();
if (part == "gauge") gauge();
if (part == "assembly") assembly();
if (part == "pieces") { bracket(); translate([75, -25, 0]) clip(); }
if (part == "bare") { for (s = [-1, 1]) translate([s < 0 ? -127.8 : 0.2, -64, 0]) panel(); for (x = [-17, 17, -111, 111]) translate([x, 0, 0]) hub(); color([1, .55, .1]) bracket(); }
