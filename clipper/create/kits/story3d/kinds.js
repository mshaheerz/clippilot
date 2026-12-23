/* 3D Story kit: every kind of animal and person, as numbers for body.js. story3d.py reads the names from this file
   (one "  name: {" or "  name: [" per line), so a new kind is one new line here. */
"use strict";
/* starting shapes; a kind takes one and changes what is different */
const FORMS = {
  fish: { P: [-.30, .55], C: [.06, .57], N: [.22, .57], H: [.36, .56], rP: .10, rW: .165, rC: .19, rN: .175, zs: .66, hd: [.18, .15, .15], sn: .10, sr: .07, eye: .052, eyeA: 68, eyeY: .25, arm: [.10, .10], ar: .045, hand: .055, leg: [.06, .06], lr: .035, foot: .03, sprawl: .16, shz: .08, hpz: .05, tail: .30, tr: .075, fin: 1, dorsal: 1, swim: 1, mouth: .05, body: "#2f9fb0", belly: "#ffe6b8", face: "#2f9fb0", limb: "#ff9a4a" },
  low: { P: [-.34, .25], C: [.18, .27], N: [.36, .31], H: [.54, .33], rP: .13, rW: .16, rC: .155, rN: .125, hd: [.18, .10, .15], sn: .15, sr: .085, snY: -.1, eye: .05, eyeA: 60, eyeY: .7, arm: [.16, .15], ar: .055, hand: .055, leg: [.16, .15], lr: .06, foot: .09, sprawl: .19, tail: .62, tr: .095, fin: 0, dorsal: 0, stride: .55, lift: .07, mouth: .075, body: "#5f8f4a", belly: "#e9dfa0", face: "#5f8f4a", limb: "#557f42" },
  small: { P: [-.22, .34], C: [.16, .34], N: [.30, .42], H: [.42, .50], rP: .175, rW: .17, rC: .15, rN: .115, hd: [.145, .125, .13], sn: .15, sr: .042, snY: -.2, ear: .085, earY: .75, eye: .042, eyeA: 48, eyeY: .3, nose: .026, arm: [.15, .15], ar: .042, hand: .042, leg: [.17, .17], lr: .055, foot: .10, sprawl: .05, tail: .55, tr: .026, curl: .25, stride: .5, lift: .09, mouth: .03, body: "#8a5a38", belly: "#f0d8b8", face: "#a06a44", limb: "#8a5a38" },
  four: { P: [-.42, .78], C: [.30, .80], N: [.50, .98], H: [.66, 1.14], rP: .21, rW: .20, rC: .23, rN: .14, hd: [.19, .165, .165], sn: .16, sr: .085, snY: -.3, ear: .085, earY: .85, eye: .046, eyeA: 40, eyeY: .28, nose: .034, arm: [.36, .36], ar: .068, hand: .07, leg: [.36, .36], lr: .085, foot: .10, sprawl: .01, shz: .13, hpz: .12, tail: .55, tr: .04, stride: 1.1, lift: .14, mouth: .07, body: "#a87a4a", belly: "#ecd9b8", face: "#c49a66", limb: "#a87a4a" },
  bird: { P: [-.12, .40], C: [.10, .50], N: [.18, .64], H: [.22, .78], rP: .13, rW: .16, rC: .155, rN: .09, hd: [.115, .115, .11], sn: .0, sr: .05, eye: .036, eyeA: 50, eyeY: .2, beak: .13, arm: [.05, .05], arms: 0, leg: [.13, .13], lr: .028, foot: .09, sprawl: 0, hpz: .07, tail: .28, tr: .07, fin: .35, wing: .62, biped: 1, stride: .35, lift: .06, mouth: 0, body: "#5aa0dc", belly: "#f6f1e4", face: "#5aa0dc", limb: "#e8a040", patC: "#2c4a78" },
  ape: { P: [-.22, .60], C: [.18, .88], N: [.30, 1.02], H: [.42, 1.12], rP: .20, rW: .20, rC: .235, rN: .15, hd: [.185, .185, .18], sn: .085, sr: .115, snY: -.38, snC: 1, ear: .06, earY: .05, eye: .046, eyeA: 23, eyeY: .1, brow: .045, nose: .03, arm: [.44, .42], ar: .078, hand: .08, leg: [.30, .30], lr: .09, foot: .17, sprawl: .07, shz: .19, hpz: .11, stride: 1.15, lift: .12, mouth: .085, body: "#33261f", belly: "#4a382e", face: "#a07a62", limb: "#2e221c" },
  human: { P: [0, .92], C: [.02, 1.29], N: [.03, 1.47], H: [.07, 1.67], rP: .135, rW: .125, rC: .155, rN: .066, hd: [.18, .20, .18], sn: .012, sr: .07, snY: -.45, ear: .046, earY: -.05, eye: .05, eyeA: 22, eyeY: .02, brow: .014, nose: .036, arm: [.29, .27], ar: .045, hand: .052, leg: [.43, .41], lr: .068, foot: .18, sprawl: 0, shz: .165, hpz: .08, hair: 1, cloth: 1, biped: 1, stride: 1.35, lift: .11, mouth: .065, body: "#b9774f", belly: "#b9774f", face: "#c4835a", limb: "#b9774f", hairC: "#21130c", clothC: "#c98a4a" },
};
const ANIMALS = {
  /* water */
  fish: ["fish", {}],
  goldfish: ["fish", { body: "#ff8a2a", belly: "#ffe0a0", face: "#ff8a2a", limb: "#ffb84a", size: .7 }],
  shark: ["fish", { P: [-.42, .6], C: [.1, .62], N: [.34, .62], H: [.56, .62], rP: .10, rW: .18, rC: .2, rN: .18, zs: .85, sn: .17, sr: .09, dorsal: 1.5, fin: 1.2, tail: .45, eye: .03, mouth: .1, body: "#6f8296", belly: "#eef3f6", face: "#6f8296", limb: "#5f7286", size: 1.9 }],
  whale: ["fish", { P: [-.5, .7], C: [.1, .74], N: [.34, .74], H: [.6, .72], rP: .15, rW: .29, rC: .33, rN: .3, zs: .95, hd: [.32, .27, .28], sn: .08, sr: .16, dorsal: .4, fin: 1.3, tail: .6, tr: .12, eye: .026, eyeY: -.1, mouth: .13, body: "#3a5f8a", belly: "#e8eef2", face: "#3a5f8a", limb: "#33557c", size: 3 }],
  dolphin: ["fish", { P: [-.4, .6], C: [.06, .63], N: [.24, .63], H: [.42, .63], rN: .165, sn: .2, sr: .042, snY: -.15, dorsal: .9, tail: .42, tr: .07, eye: .034, mouth: .05, body: "#5f8fb4", belly: "#eaf3f8", face: "#5f8fb4", limb: "#4f7fa4", size: 1.6 }],
  ancientfish: ["fish", { arm: [.12, .12], ar: .06, body: "#4f8a7a", belly: "#e8dcb0", limb: "#3f6f60", face: "#4f8a7a", spots: .8, patC: "#2f5a50" }],
  /* reptiles, amphibians, old ones */
  tetrapod: ["low", { fin: .55, dorsal: .45 }],
  lizard: ["low", { tail: .8, tr: .07, body: "#6fae3c", belly: "#e8eab0", face: "#6fae3c", limb: "#5f9a34", spike: .06, size: .7 }],
  crocodile: ["low", { sn: .34, sr: .07, tail: .9, tr: .12, spike: .09, hornC: "#3f6030", body: "#4f7a3f", face: "#4f7a3f", limb: "#456c37", mouth: .11, size: 1.7 }],
  frog: ["low", { P: [-.12, .2], C: [.08, .27], N: [.16, .32], H: [.24, .36], hd: [.17, .12, .18], sn: .04, sr: .1, tail: 0, eye: .062, eyeY: .95, eyeA: 50, leg: [.2, .2], sprawl: .16, body: "#58b43c", face: "#58b43c", limb: "#4a9c32", belly: "#eef2b0", size: .6 }],
  turtle: ["low", { tail: .16, shell: .34, clothC: "#7a5a30", patC: "#4a3418", spots: .9, body: "#7a9c4a", face: "#7a9c4a", limb: "#7a9c4a", size: 1 }],
  snake: ["low", { P: [-.2, .1], C: [.12, .12], N: [.3, .24], H: [.44, .36], rP: .085, rW: .09, rC: .085, rN: .075, hd: [.13, .075, .1], sn: .05, sr: .05, tail: 1.5, tr: .08, legs: 0, arms: 0, eye: .03, body: "#7a9a34", face: "#7a9a34", spots: .9, patC: "#4a5f1c", belly: "#e8dfa0" }],
  trex: ["low", { P: [-.2, .95], C: [.26, 1.1], N: [.46, 1.34], H: [.7, 1.5], rP: .25, rW: .24, rC: .22, rN: .16, hd: [.25, .19, .17], sn: .24, sr: .13, snY: -.25, eye: .045, eyeA: 55, eyeY: .45, arm: [.13, .12], ar: .04, hand: .04, leg: [.5, .46], lr: .14, foot: .24, sprawl: .02, shz: .16, hpz: .15, tail: 1.3, tr: .19, biped: 1, stride: 1.6, lift: .2, mouth: .14, body: "#7a8a44", belly: "#e0d6a0", face: "#7a8a44", limb: "#6c7a3c", stripes: .6, patC: "#4a5628", size: 2.2 }],
  longneck: ["four", { P: [-.55, 1.0], C: [.34, 1.02], N: [.75, 1.6], H: [1.0, 2.15], rP: .32, rW: .36, rC: .32, rN: .13, hd: [.14, .10, .10], sn: .1, sr: .07, ear: 0, nose: 0, eye: .032, tail: 1.6, tr: .17, arm: [.46, .46], ar: .11, leg: [.46, .46], lr: .13, foot: .12, body: "#6f97a0", face: "#6f97a0", limb: "#658c95", belly: "#dfe6d0", size: 3 }],
  triceratops: ["four", { rP: .28, rW: .3, rC: .28, H: [.68, .95], N: [.5, .92], hd: [.24, .2, .2], horn: .3, nhorn: .16, nose: 0, ear: 0, sn: .2, sr: .11, mane: .5, hairC: "#b07a4a", tail: .7, tr: .13, body: "#9a7a54", face: "#9a7a54", limb: "#8a6c4a", size: 1.8 }],
  dragon: ["four", { rP: .24, rC: .25, N: [.56, 1.22], H: [.76, 1.5], hd: [.2, .15, .15], sn: .2, sr: .085, ear: 0, horn: .24, spike: .13, wing: 1.25, tail: 1.3, tr: .12, eyeC: "#e0a010", body: "#b0322c", belly: "#f0c070", face: "#b0322c", limb: "#9c2a26", sleeve: "#8a221e", patC: "#e07a3a", size: 2 }],
  /* small mammals */
  mammal: ["small", {}],
  mouse: ["small", { ear: .12, body: "#9a938c", belly: "#f0e8e0", face: "#b0a8a0", limb: "#d8a0a0", size: .5 }],
  rabbit: ["small", { ear: .07, earL: 3, earY: .9, tail: .08, tr: .06, sn: .06, sr: .06, leg: [.22, .22], hd: [.145, .14, .13], body: "#c8b49a", belly: "#ffffff", face: "#d8c8b0", limb: "#c8b49a", size: .8 }],
  squirrel: ["small", { tail: .7, tr: .12, curl: 1, body: "#b0622c", belly: "#fff0dc", face: "#b0622c", limb: "#a05826", size: .7 }],
  /* four-legged */
  dog: ["four", { P: [-.32, .56], C: [.24, .58], N: [.40, .72], H: [.52, .86], rP: .15, rW: .15, rC: .17, rN: .11, hd: [.155, .14, .14], arm: [.26, .26], ar: .05, leg: [.26, .26], lr: .06, ear: .09, earY: .5, earL: 1.3, tail: .4, curl: .3, body: "#c08a4c", face: "#d8a868", limb: "#c08a4c", size: 1 }],
  cat: ["four", { P: [-.28, .42], C: [.2, .43], N: [.32, .54], H: [.42, .64], rP: .12, rW: .12, rC: .13, rN: .09, hd: [.135, .125, .135], sn: .05, sr: .055, arm: [.2, .2], ar: .04, leg: [.2, .2], lr: .048, ear: .062, earL: 1.5, tail: .6, curl: .8, stripes: .8, patC: "#8a4a1c", body: "#e08a3c", face: "#f0b070", limb: "#e08a3c", eyeC: "#4a8a2c", size: .9 }],
  wolf: ["four", { P: [-.36, .66], C: [.28, .68], N: [.46, .82], H: [.6, .96], rP: .15, rW: .15, rC: .19, rN: .14, hd: [.165, .14, .145], sn: .19, sr: .065, arm: [.3, .3], leg: [.3, .3], ear: .075, earL: 1.6, tail: .5, tr: .07, mane: .25, hairC: "#6a6e76", body: "#7c818a", belly: "#dfe2e6", face: "#c4c8ce", limb: "#7c818a", eyeC: "#d8a020", size: 1.1 }],
  fox: ["four", { P: [-.3, .48], C: [.22, .5], N: [.36, .62], H: [.48, .74], rP: .12, rW: .12, rC: .14, rN: .1, hd: [.14, .12, .13], sn: .17, sr: .045, arm: [.22, .22], ar: .04, leg: [.22, .22], lr: .05, ear: .08, earL: 1.5, tail: .6, tr: .09, footC: "#3a2418", body: "#e0702c", belly: "#fff4e4", face: "#f0a060", limb: "#e0702c", size: .9 }],
  lion: ["four", { mane: .9, hairC: "#8a4a1c", tuft: 1, patC: "#6a3814", ear: .06, body: "#d8a050", face: "#e8bc78", limb: "#d8a050", belly: "#f4e0b8", size: 1.4 }],
  lioness: ["four", { tuft: 1, patC: "#6a3814", ear: .07, body: "#d8a860", face: "#e8c080", limb: "#d8a860", size: 1.3 }],
  tiger: ["four", { stripes: 1, patC: "#20140c", ear: .065, body: "#ea8a2c", face: "#f4b468", limb: "#ea8a2c", belly: "#fff4e0", size: 1.4 }],
  leopard: ["four", { spots: 1, spotF: 24, patC: "#3a2410", ear: .06, rP: .17, rC: .19, body: "#e0aa54", face: "#ecc480", limb: "#e0aa54", size: 1.2 }],
  bear: ["four", { rP: .28, rW: .28, rC: .29, rN: .2, hd: [.22, .2, .2], sn: .12, sr: .09, ear: .07, tail: .08, ar: .1, lr: .12, body: "#6a4426", face: "#9a7048", limb: "#5e3c20", belly: "#7a5230", size: 1.5 }],
  polarbear: ["four", { rP: .28, rW: .28, rC: .29, rN: .2, hd: [.21, .18, .19], sn: .15, sr: .08, ear: .055, tail: .08, ar: .1, lr: .12, body: "#f2f0e8", face: "#f2f0e8", limb: "#ece8dc", belly: "#ffffff", size: 1.6 }],
  panda: ["four", { rP: .27, rW: .28, rC: .28, rN: .2, hd: [.22, .21, .21], sn: .07, sr: .09, ear: .075, tail: .06, ar: .1, lr: .12, body: "#f6f4ee", face: "#f6f4ee", limb: "#24242a", legC: "#24242a", belly: "#ffffff", size: 1.4 }],
  elephant: ["four", { P: [-.45, .98], C: [.34, 1.02], N: [.54, 1.16], H: [.74, 1.28], rP: .34, rW: .37, rC: .35, rN: .24, hd: [.25, .26, .23], sn: .03, sr: .1, nose: 0, ear: .24, earY: .1, eye: .036, eyeA: 55, trunk: .85, tusk: .3, arm: [.42, .4], ar: .13, leg: [.42, .4], lr: .15, foot: .08, tail: .5, tr: .03, body: "#8d929c", belly: "#a4a8b0", face: "#989da6", limb: "#858a94", size: 2.1 }],
  mammoth: ["four", { P: [-.45, .98], C: [.34, 1.06], N: [.54, 1.22], H: [.74, 1.36], rP: .34, rW: .39, rC: .4, rN: .26, hd: [.25, .3, .24], sn: .03, sr: .1, nose: 0, ear: .1, eye: .034, eyeA: 55, trunk: .85, tusk: .75, hump: .2, arm: [.42, .4], ar: .15, leg: [.42, .4], lr: .17, foot: .08, tail: .3, body: "#6a4228", belly: "#5a3822", face: "#7a5030", limb: "#5e3a22", size: 2.2 }],
  rhino: ["four", { rP: .31, rW: .33, rC: .32, rN: .22, N: [.52, .86], H: [.74, .86], hd: [.22, .18, .18], sn: .2, sr: .11, nhorn: .24, nose: 0, ear: .06, tail: .3, ar: .11, lr: .13, body: "#8a8680", face: "#8a8680", limb: "#7e7a74", size: 1.7 }],
  hippo: ["four", { P: [-.42, .56], C: [.3, .56], N: [.5, .62], H: [.7, .68], rP: .32, rW: .35, rC: .32, rN: .24, hd: [.22, .19, .2], sn: .18, sr: .15, ear: .045, arm: [.2, .2], ar: .11, leg: [.2, .2], lr: .12, tail: .15, body: "#8a7480", face: "#a88a94", limb: "#806a76", size: 1.6 }],
  giraffe: ["four", { P: [-.4, 1.2], C: [.3, 1.3], N: [.6, 2.0], H: [.78, 2.55], rP: .2, rW: .2, rC: .22, rN: .11, hd: [.15, .13, .12], sn: .16, sr: .06, horn: .1, hornC: "#6a4a28", ear: .08, arm: [.6, .58], ar: .06, leg: [.56, .54], lr: .075, spots: 1.2, patC: "#9a5a20", tail: .6, tuft: 1, body: "#f0c468", face: "#f0d090", limb: "#f0d090", size: 1.7 }],
  horse: ["four", { P: [-.45, .98], C: [.32, 1.0], N: [.58, 1.3], H: [.76, 1.56], rP: .22, rW: .21, rC: .23, rN: .13, hd: [.18, .13, .12], sn: .22, sr: .075, ear: .06, earL: 1.6, arm: [.47, .46], ar: .06, leg: [.47, .46], lr: .08, footC: "#2a1c14", mane: .25, hairC: "#2a1a10", tail: .7, tr: .07, body: "#8a5430", face: "#8a5430", limb: "#8a5430", belly: "#9a6440", stride: 1.5, size: 1.35 }],
  zebra: ["four", { P: [-.42, .9], C: [.3, .92], N: [.54, 1.18], H: [.7, 1.4], rN: .13, hd: [.18, .13, .12], sn: .2, sr: .075, arm: [.42, .42], ar: .055, leg: [.42, .42], lr: .075, stripes: 1.2, patC: "#1a1a1e", mane: .2, hairC: "#1a1a1e", body: "#f8f6f0", face: "#f8f6f0", limb: "#f8f6f0", belly: "#ffffff", size: 1.3 }],
  cow: ["four", { rP: .26, rW: .28, rC: .26, horn: .16, ear: .08, earY: .5, sn: .16, sr: .1, tuft: 1, spots: 1.2, patC: "#2a2022", body: "#f6f2ea", face: "#f6e2d4", limb: "#f6f2ea", size: 1.4 }],
  bull: ["four", { rP: .27, rW: .3, rC: .32, rN: .22, horn: .3, ear: .07, earY: .5, sn: .16, sr: .1, tuft: 1, hump: .1, body: "#3a2a24", face: "#4a3830", limb: "#332420", belly: "#4a3830", size: 1.5 }],
  goat: ["four", { P: [-.3, .56], C: [.22, .58], N: [.38, .76], H: [.5, .92], rP: .15, rW: .17, rC: .16, rN: .09, hd: [.13, .12, .11], sn: .13, arm: [.26, .26], ar: .042, leg: [.26, .26], lr: .05, horn: .2, ear: .07, earY: .3, tail: .14, beard: .4, hairC: "#e8e0d0", body: "#e8e0d0", face: "#e8e0d0", limb: "#d8cdb8", size: 1 }],
  sheep: ["four", { P: [-.28, .56], C: [.2, .58], N: [.36, .68], H: [.5, .76], rP: .24, rW: .26, rC: .24, rN: .15, hd: [.13, .12, .11], sn: .1, arm: [.22, .22], ar: .045, leg: [.22, .22], lr: .05, ear: .07, earY: .3, tail: .08, body: "#f8f4ea", belly: "#f8f4ea", face: "#4a4040", limb: "#4a4040", size: 1 }],
  pig: ["four", { P: [-.28, .42], C: [.22, .43], N: [.36, .48], H: [.5, .54], rP: .21, rW: .23, rC: .21, rN: .16, hd: [.16, .14, .14], sn: .12, sr: .07, arm: [.16, .16], ar: .05, leg: [.16, .16], lr: .055, tail: .18, curl: 1, ear: .07, body: "#f0a4a8", belly: "#f8c4c4", face: "#f4b4b6", limb: "#e8989c", size: 1 }],
  deer: ["four", { P: [-.34, .82], C: [.26, .84], N: [.46, 1.1], H: [.6, 1.32], rP: .16, rW: .155, rC: .17, rN: .085, hd: [.14, .115, .11], sn: .14, sr: .052, antler: .38, ear: .075, earL: 1.4, arm: [.4, .4], ar: .04, leg: [.4, .4], lr: .055, tail: .12, spots: .7, spotF: 22, patC: "#f0dcb8", body: "#b07040", face: "#c08850", limb: "#a86a3c", size: 1.2 }],
  camel: ["four", { P: [-.42, 1.06], C: [.3, 1.06], N: [.6, 1.2], H: [.74, 1.6], rP: .2, rW: .22, rC: .22, rN: .1, hump: .3, hd: [.15, .12, .11], sn: .18, sr: .07, ear: .045, arm: [.5, .5], ar: .055, leg: [.5, .5], lr: .07, tail: .4, body: "#cfa060", face: "#dab47c", limb: "#c49656", size: 1.5 }],
  kangaroo: ["low", { P: [-.1, .56], C: [.1, .92], N: [.18, 1.1], H: [.28, 1.26], rP: .2, rW: .17, rC: .13, rN: .08, hd: [.13, .115, .11], sn: .13, sr: .05, snY: -.25, ear: .07, earL: 2, earY: .9, eye: .038, eyeA: 45, eyeY: .3, nose: .026, arm: [.16, .15], ar: .035, leg: [.32, .34], lr: .1, foot: .3, sprawl: 0, tail: .9, tr: .11, biped: 1, body: "#b8804c", belly: "#f0dcc0", face: "#c49060", limb: "#b07844", size: 1.1 }],
  /* birds */
  bird: ["bird", { size: .8 }],
  eagle: ["bird", { wing: 1.0, beak: .15, body: "#5a3a22", face: "#f6f2e8", belly: "#5a3a22", patC: "#2a1a10", beakC: "#f0b020", size: 1.3 }],
  crow: ["bird", { body: "#22242c", face: "#22242c", belly: "#2c2e38", patC: "#14151a", limb: "#2a2a2a", beakC: "#33343c", size: .8 }],
  parrot: ["bird", { beak: .08, tail: .5, body: "#38a83c", face: "#e03a3a", belly: "#f0d040", patC: "#2a60c8", size: .8 }],
  chicken: ["bird", { wing: .36, rP: .16, rW: .19, rC: .18, body: "#f6f0e4", face: "#f6f0e4", belly: "#ffffff", patC: "#e0d4bc", spike: 0, mane: .1, hairC: "#e03a34", size: .8 }],
  duck: ["bird", { wing: .4, beak: .15, body: "#f4d03c", face: "#f4d03c", belly: "#fbe68a", patC: "#e0b020", beakC: "#f08020", size: .7 }],
  owl: ["bird", { P: [-.04, .34], C: [.02, .5], N: [.03, .62], H: [.05, .76], rP: .16, rW: .19, rC: .18, rN: .16, hd: [.17, .16, .18], beak: .05, eye: .066, eyeA: 24, ear: .05, earY: .9, tail: .16, wing: .6, spots: .8, spotF: 24, body: "#8a6440", face: "#c8a878", belly: "#e8d4b0", patC: "#5a3c20", eyeC: "#f0a010", size: .9 }],
  penguin: ["bird", { P: [-.02, .28], C: [.0, .56], N: [.0, .72], H: [.03, .88], rP: .18, rW: .2, rC: .17, rN: .12, hd: [.13, .13, .125], beak: .1, wing: .42, tail: .12, fin: 0, leg: [.07, .07], body: "#23262f", face: "#23262f", belly: "#ffffff", patC: "#23262f", size: 1 }],
  ostrich: ["bird", { P: [-.2, .98], C: [.12, 1.02], N: [.32, 1.5], H: [.38, 1.86], rP: .2, rW: .25, rC: .2, rN: .05, hd: [.1, .085, .08], beak: .1, wing: .5, leg: [.45, .45], lr: .05, foot: .16, tail: .25, body: "#2a2628", face: "#e8b8a0", belly: "#2a2628", limb: "#e0a890", stride: 1.3, size: 1.2 }],
  /* apes and early people */
  monkey: ["ape", { P: [-.24, .56], C: [.20, .62], N: [.31, .76], H: [.41, .92], rP: .145, rW: .135, rC: .165, rN: .095, hd: [.185, .185, .19], sn: .075, sr: .095, ear: .085, earY: .1, eye: .058, eyeA: 24, eyeY: .12, brow: 0, nose: .018, arm: [.29, .29], ar: .048, hand: .058, leg: [.29, .29], lr: .062, foot: .13, sprawl: .03, shz: .12, hpz: .09, tail: .85, tr: .032, curl: 1, stride: 1.0, lift: .13, mouth: .07, body: "#8a5530", belly: "#e8c090", face: "#f0c49a", limb: "#7a4a2a" }],
  gorilla: ["ape", { size: 1.15 }],
  chimp: ["ape", { rP: .17, rW: .165, rC: .2, rN: .12, brow: .03, body: "#2c2220", face: "#c49a80", size: .95 }],
  earlyhuman: ["human", { P: [-.02, .88], C: [.05, 1.26], N: [.10, 1.44], H: [.16, 1.60], rP: .15, rW: .135, rC: .175, rN: .08, hd: [.17, .18, .165], sn: .045, sr: .085, snY: -.42, snC: .7, ear: .045, earY: 0, eye: .046, eyeA: 22, eyeY: .05, brow: .04, nose: .034, arm: [.30, .28], ar: .053, hand: .056, leg: [.44, .43], lr: .08, foot: .19, shz: .175, hpz: .085, hair: .85, beard: .3, cloth: .5, body: "#8f5c3e", belly: "#9a6646", face: "#a06a4a", limb: "#8f5c3e", hairC: "#22150e", clothC: "#4a2e1a" }],
};
/* people: [age and build, clothes]. A cast member's own colours come on top */
const _pants = c => ({ legC: c, footC: "#2e2622" }), _robe = (c, r = 1) => ({ clothC: c, sleeve: c, robe: r });
const PEOPLE = {
  man: [{}, { clothC: "#3f78b8", ..._pants("#3a4256") }],
  woman: [{ hairL: .5, shz: .145, hpz: .085, rW: .11, rC: .148 }, { clothC: "#c8485e", sleeve: "#c8485e", robe: .55 }],
  boy: [{ kid: 1 }, { clothC: "#e8963a", ..._pants("#46658a") }],
  girl: [{ kid: 1, hairL: .45 }, { clothC: "#e86a9a", sleeve: "#e86a9a", robe: .5 }],
  baby: [{ kid: 2, hair: .5 }, { clothC: "#f4e6b8", sleeve: "#f4e6b8", legC: "#f4e6b8", footC: "#f4e6b8" }],
  oldman: [{ old: 1, beard: .6 }, { clothC: "#6f7a68", ..._pants("#5a5248") }],
  oldwoman: [{ old: 1, hairL: .15 }, { ..._robe("#8a6a9a", .8) }],
  king: [{ beard: .5, hat: "crown", cape: 1 }, { ..._robe("#8a2438"), capeC: "#5a1626" }],
  queen: [{ hairL: .7, hat: "crown", rW: .11 }, { ..._robe("#6a3a9a") }],
  prince: [{ hat: "crown" }, { clothC: "#2f5fae", ..._pants("#ece4d0") }],
  princess: [{ hairL: .8, rW: .11 }, { ..._robe("#f09ac0") }],
  soldier: [{ hat: "helmet" }, { clothC: "#66744a", sleeve: "#66744a", ..._pants("#525e3c") }],
  knight: [{ hat: "helmet", cape: .8, metal: .5 }, { clothC: "#a8b2be", sleeve: "#a8b2be", limb: "#a8b2be", ..._pants("#8c96a4"), capeC: "#a02c34" }],
  warrior: [{ beard: .3, hat: "headband" }, { clothC: "#7a4a28", ..._pants("#7a4a28") }],
  farmer: [{ hat: "straw" }, { clothC: "#d8d0b8", ..._pants("#6a86a8") }],
  worker: [{ hat: "hardhat" }, { clothC: "#f08a2c", sleeve: "#3f5878", ..._pants("#3f5878") }],
  doctor: [{}, { ..._robe("#f6f8fa", .55), ..._pants("#5a86a0") }],
  scientist: [{ hair: 1.12 }, { ..._robe("#f6f8fa", .55), ..._pants("#4a4a58") }],
  teacher: [{}, { clothC: "#4a7a5a", ..._pants("#4a4440") }],
  police: [{ hat: "cap" }, { clothC: "#34507e", sleeve: "#34507e", ..._pants("#263a5c") }],
  businessman: [{}, { clothC: "#2c3444", sleeve: "#2c3444", ..._pants("#2c3444") }],
  astronaut: [{ hat: "bubble", ar: .062, lr: .088, rW: .16 }, { clothC: "#eef2f6", sleeve: "#eef2f6", limb: "#eef2f6", legC: "#eef2f6", footC: "#8a94a4" }],
  monk: [{ hair: 0 }, { ..._robe("#d8782c") }],
  priest: [{ beard: .5 }, { ..._robe("#f4efe2") }],
  wizard: [{ old: 1, beard: 1.4, hat: "wizard" }, { ..._robe("#5a48a8") }],
  sailor: [{ hat: "cap", beard: .3 }, { clothC: "#f0f4f8", ..._pants("#2c4a78") }],
  merchant: [{ hat: "turban", beard: .4 }, { ..._robe("#c8963a", .8) }],
  thief: [{ hat: "headband" }, { clothC: "#2a2a32", sleeve: "#2a2a32", ..._pants("#2a2a32") }],
  caveman: [{ beard: .8, hairL: .3 }, { clothC: "#8a5a34" }],
  player: [{}, { clothC: "#d83a3a", ..._pants("#f4f4f4") }],
  superhero: [{ cape: 1.2, rC: .18, shz: .18 }, { clothC: "#2c5fd0", sleeve: "#2c5fd0", limb: "#2c5fd0", ..._pants("#2c5fd0"), footC: "#d03030", capeC: "#d03030" }],
  angel: [{ hat: "halo", wing: 1.1, hairL: .4 }, { ..._robe("#ffffff"), patC: "#ffffff" }],
  ghost: [{ hair: 0, legs: 0, ear: 0, nose: 0 }, { ..._robe("#eef4fa"), body: "#eef4fa", face: "#eef4fa", limb: "#eef4fa" }],
  zombie: [{ hair: .9 }, { body: "#8aa86a", face: "#94b272", limb: "#8aa86a", clothC: "#5a5248", ..._pants("#4a4440") }],
  alien: [{ hair: 0, ear: 0, nose: 0, hd: [.2, .24, .22], eye: .075, rW: .09, rC: .11, cloth: 0, brow: 0 }, { body: "#7ac46a", belly: "#a8e08c", face: "#7ac46a", limb: "#6ab45a", legC: "#6ab45a", footC: "#4f9042", eyeC: "#101010" }],
  robot: [{ hair: 0, ear: .05, nose: 0, metal: 1, brow: 0, hd: [.18, .17, .18], ar: .05 }, { body: "#aab6c4", belly: "#c8d2dc", face: "#c8d2dc", limb: "#8c9aaa", clothC: "#e0e6ec", sleeve: "#8c9aaa", legC: "#8c9aaa", footC: "#5a6674", eyeC: "#20b8f0" }],
};
const SKINS = { light: "#eab894", fair: "#eab894", tan: "#cf9467", brown: "#b0703f", dark: "#7a4a2c" };
const HAIRS = { black: "#21130c", brown: "#5a341c", blonde: "#dcae5a", red: "#b04a1c", grey: "#b4b2ae", white: "#f2f0ec" };
const COLOUR_WORDS = { red: "#d0383a", orange: "#ec8430", yellow: "#f2c53a", green: "#4a9c48", teal: "#2f9a98", blue: "#3a6fc8", navy: "#2a3f6e", purple: "#7a4ab0", pink: "#ec78a8", white: "#f6f4ee", cream: "#ecdfc0", grey: "#8d929c", silver: "#b8c2ce", black: "#26262c", brown: "#7c4e2c", gold: "#e0aa2c" };
const colourOf = c => /^#[0-9a-f]{6}$/i.test(c || "") ? c : COLOUR_WORDS[c];

/* a cast member of the script {kind, color, color2, skin, hair, hat, size, features: {horn: .3}} -> {s: numbers, hat} */
function makeKind(who) {
  const k = who.kind, c1 = colourOf(who.color), c2 = colourOf(who.color2); let o, hat = "";
  if (PEOPLE[k]) {
    const [b, c] = PEOPLE[k], sk = SKINS[who.skin] || SKINS[["tan", "brown", "light", "brown"][hash(who.id || k) % 4]], face = mix(sk, "#ffd8b8", .12);
    o = { ...FORMS.human, body: sk, belly: sk, limb: sk, face, ...b, ...c }; hat = b.hat || "";
    if (!c.legC) o.legC = sk; if (!c.footC) o.footC = "#5a3a24";
    if (b.old) { Object.assign(o, { hairC: "#d8d6d0", C: [.07, 1.25], N: [.12, 1.41], H: [.18, 1.59] }); }
    if (b.kid) { const f = b.kid > 1 ? .72 : .86; Object.assign(o, { P: [0, .92 * f - .03], C: [.02, 1.22 * f], N: [.03, 1.38 * f], H: [.06, 1.38 * f + .23], hd: [.2, .21, .2], eye: .058, leg: [.43 * f - .02, .41 * f - .02], arm: [.27 * f, .25 * f], shz: .14, rC: .14, size: b.kid > 1 ? .6 : .82, stride: 1.05 }); }
    const hc = HAIRS[who.hair] || colourOf(who.hair); if (hc) o.hairC = hc; else if (!b.old) o.hairC = [HAIRS.black, HAIRS.black, HAIRS.brown, "#3a2214"][hash("h" + (who.id || k)) % 4];
    if (c1) { o.clothC = c1; if (c.sleeve && c.sleeve === c.clothC) o.sleeve = c1; if (c.legC && c.legC === c.clothC) o.legC = c1; if (["robot", "alien", "ghost"].includes(k)) Object.assign(o, { body: c1, face: mix(c1, "#ffffff", .25), limb: c1, legC: c1 }); }
    if (c2) { if (o.cape) o.capeC = c2; else if (o.robe > .3) o.sleeve = c2; else o.legC = c2; }
  } else {
    const [f, d] = ANIMALS[k] || ANIMALS.mammal; o = { ...FORMS[f], ...d };
    if (c1) Object.assign(o, { body: c1, face: mix(c1, "#ffffff", f === "ape" ? .5 : .16), limb: c1 }); if (c1 && o.wing) o.sleeve = c1; else if (o.wing && !d.sleeve) o.sleeve = o.body;
    if (c2) Object.assign(o, { patC: c2, belly: c2 });
  }
  for (const [q, v] of Object.entries(who.features || {})) o[q] = v;
  if (who.hat) hat = who.hat === "none" ? "" : who.hat; if (hat && !["crown", "headband", "halo", "bubble"].includes(hat)) o.hair = Math.min(o.hair || 0, .97);
  o.size = (o.size || 1) * (who.size || 1);
  return { s: species(o), hat, person: !!PEOPLE[k] };
}
