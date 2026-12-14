// Prototipo geométrico en mm. No dimensionado para carga ni motor.
pieza = "conjunto";  // [conjunto,base,brazo]
pasador = 5.2;       // Diámetro del agujero; comprobar tolerancia de fabricación.
pivot_z = 48;
centro_oreja_y = 20; // Hueco de 34 mm entre las orejas de 6 mm.
ancho_brazo = 24;
distancia_punta = 100;
$fn = 32;

module eje_y(d,l) {
    rotate([90,0,0]) cylinder(d=d,h=l,center=true);
}
module base() {
    difference() {
        union() {
            translate([-40,-35,0]) cube([80,70,6]);
            for (y=[-centro_oreja_y,centro_oreja_y])
                translate([0,y,0]) hull() {
                    translate([-18,-3,5]) cube([36,6,7]);
                    translate([0,0,pivot_z]) eje_y(18,6);
                }
        }
        for (x=[-31,31], y=[-26,26])
            translate([x,y,3]) cylinder(d=4.5,h=8,center=true);
        translate([0,0,pivot_z]) eje_y(pasador,60);
    }
}
module brazo() {
    difference() {
        union() {
            hull() {
                eje_y(18,ancho_brazo);
                translate([distancia_punta,0,0]) eje_y(16,ancho_brazo);
            }
        }
        eje_y(pasador,ancho_brazo+2);
        translate([distancia_punta,0,0]) eje_y(4.2,ancho_brazo+2);
    }
}
if (pieza=="base") base();
else if (pieza=="brazo") brazo();
else {
    color("SlateGray") base();
    color("DodgerBlue") translate([0,0,pivot_z]) rotate([0,-30,0]) brazo();
}
