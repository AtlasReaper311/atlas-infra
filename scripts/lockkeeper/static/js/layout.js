/* Lockkeeper lock house: where everything is. Rooms, floors, places to stand, places for crates, and the ways between them. Classic script, shares globals with the other files in js/ (loaded in order by index.html).
   One world, the same on every screen: x runs from -30 to 1900, the ground floor stands at y 890. A wide screen sees more sky and water at the edges, a phone sees one part at a time and swipes. */
"use strict";
const WORLD={x:-30,y:130,w:1930,h:950,bottom:1080},PHONE_TOP=164;
/* room id -> x, top, width, height */
const BOX={workshop:[230,730,270,160],testing:[500,730,260,160],parcels:[990,730,210,160],break:[230,560,230,160],office:[460,560,300,160],report:[990,560,210,160],lookout:[284,392,476,158],night:[990,384,210,166],dock:[1254,858,212,110],ramone:[1472,702,340,188]};
const mid=id=>BOX[id][0]+BOX[id][2]/2;
/* where the name of each room hangs: centre x, y, widest it may be */
const SIGN={workshop:[365,893,262],testing:[630,893,252],parcels:[1095,893,204],break:[345,721,224],office:[610,721,292],report:[1095,721,204],lookout:[522,551,440],night:[1095,551,204],dock:[1360,935,196],ramone:[1642,893,330]};
/* parts of the house a phone swipes between */
const PARTS=[["Workshop",335],["Your office",628],["Stairs and tower",985],["The boat",1352],["Ramone",1648]];
/* the feet of the crew stand on these lines */
const FLOORS=[889,719,549],STAIR_LOW=912,STAIR_TOP=780,LIFT_X=957;
const floorOf=y=>y>800?0:y>630?1:2;
/* a walk from one place to another, using the stairs. Everyone comes off a seat onto the floor first */
function wayTo(ax,ay,bx,by){const a=floorOf(ay),b=floorOf(by),p=[];if(ay!==FLOORS[a])p.push([ax,FLOORS[a]]);
 for(let f=a;f!==b;f+=Math.sign(b-a))p.push(...(b>a?[[STAIR_LOW,FLOORS[f]],[STAIR_TOP,FLOORS[f+1]]]:[[STAIR_TOP,FLOORS[f]],[STAIR_LOW,FLOORS[f-1]]]));
 p.push([bx,FLOORS[b]]);if(by!==FLOORS[b])p.push([bx,by]);return p;}
/* crates: where they stand in each room, first come first placed. What does not fit is counted on the room's sign */
const SLOTS={workshop:[[380,840],[410,840],[440,840],[395,817],[425,817]],testing:[[542,844],[573,844],[557,821]],parcels:[[1020,890],[1150,882],[1150,859],[1020,867]],office:[[737,690],[737,667],[737,644]],dock:[[1302,929],[1333,929],[1364,929],[1317,906],[1348,906]]};
/* seats and standing places in the kitchen: x, y, sitting */
const REST=[[266,703,1],[314,703,1],[372,719,0],[420,719,0],[396,719,0],[444,719,0],[346,719,0]];
let vert=false; // a phone: one part of the house at a time
