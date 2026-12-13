"use client";

import { useEffect, useRef, type MutableRefObject } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

import {
  computeNextBlinkDelayMs,
  isCicaHeadBoneName,
  selectCicaClip,
  type CicaClipName,
  type CicaMood,
} from "@/lib/cicaState";

export interface CicaFlightTelemetry {
  /** Horizontal screen velocity in px/s */
  vx: number;
  /** Vertical screen velocity in px/s */
  vy: number;
  /** Normalized buoyancy height in [-1, 1] (+1 = highest, -1 = lowest) */
  bob: number;
}

export interface CicaCanvas3DProps {
  mood: CicaMood;
  isTyping?: boolean;
  overrideClip?: CicaClipName | null;
  overrideNonce?: number;
  facingYaw?: number;
  spinYaw?: number;
  spinPitch?: number;
  flightRef?: MutableRefObject<CicaFlightTelemetry>;
  reducedMotion: boolean;
  onReady?: () => void;
  onError?: (reason: string) => void;
}

const MODEL_URL = "/models/cica.glb";
const TARGET_HEIGHT = 1.34;
const FADE_DURATION = 0.32;

const CLIPS_WITHOUT_MORPHS = new Set<CicaClipName>(["Cica Wave", "Cica Nod"]);

function createGlowDiscTexture(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const grad = ctx.createRadialGradient(size / 2, size / 2, 4, size / 2, size / 2, size / 2);
  grad.addColorStop(0, "rgba(95, 194, 166, 0.34)");
  grad.addColorStop(0.5, "rgba(95, 194, 166, 0.14)");
  grad.addColorStop(1, "rgba(95, 194, 166, 0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

function createLabelTexture(
  draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void,
  w = 512,
  h = 256,
): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  draw(ctx, w, h);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

/** Realistic luxury K-beauty dropper serum bottle (glass shell, inner liquid, pipette, gold collar, printed CICA label). */
function createSerumBottle(envMap: THREE.Texture | null): THREE.Group {
  const g = new THREE.Group();

  const labelTex = createLabelTexture((ctx, w, h) => {
    ctx.fillStyle = "#fbfcf8";
    ctx.fillRect(0, 0, w, h);
    // Top & bottom botanical emerald borders
    ctx.fillStyle = "#1c7c58";
    ctx.fillRect(0, 0, w, 16);
    ctx.fillRect(0, h - 16, w, 16);
    ctx.fillStyle = "#d9b45a";
    ctx.fillRect(0, 16, w, 4);
    ctx.fillRect(0, h - 20, w, 4);

    // Repeat front branding twice around cylinder so it's readable from any spin angle
    for (const cx of [w * 0.25, w * 0.75]) {
      // Tiny leaf icon
      ctx.save();
      ctx.translate(cx, 62);
      ctx.fillStyle = "#229668";
      ctx.beginPath();
      ctx.ellipse(-7, 0, 10, 5, -0.5, 0, Math.PI * 2);
      ctx.ellipse(7, 0, 10, 5, 0.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();

      ctx.textAlign = "center";
      ctx.fillStyle = "#114d37";
      ctx.font = "800 44px system-ui, -apple-system, sans-serif";
      ctx.fillText("CICA", cx, 126);

      ctx.fillStyle = "#2b7a5b";
      ctx.font = "700 22px system-ui, -apple-system, sans-serif";
      ctx.fillText("B5 SERUM", cx, 164);

      ctx.fillStyle = "#7a9488";
      ctx.font = "600 17px system-ui, -apple-system, sans-serif";
      ctx.fillText("30 ml  •  CALMING", cx, 204);
    }
  });

  // Outer lathe-turned apothecary glass profile
  const bottlePts = [
    new THREE.Vector2(0.0, -0.068),
    new THREE.Vector2(0.032, -0.068),
    new THREE.Vector2(0.039, -0.06),
    new THREE.Vector2(0.04, 0.016),
    new THREE.Vector2(0.037, 0.028),
    new THREE.Vector2(0.024, 0.038),
    new THREE.Vector2(0.017, 0.044),
    new THREE.Vector2(0.017, 0.056),
  ];
  const outerGlassMat = new THREE.MeshPhysicalMaterial({
    color: 0x25b07e,
    emissive: 0x0a3d2a,
    emissiveIntensity: 0.16,
    roughness: 0.08,
    metalness: 0.02,
    clearcoat: 1.0,
    clearcoatRoughness: 0.06,
    transparent: true,
    opacity: 0.68,
    envMap,
    envMapIntensity: 1.45,
  });
  const outerGlass = new THREE.Mesh(new THREE.LatheGeometry(bottlePts, 28), outerGlassMat);
  g.add(outerGlass);

  // Inner glowing emerald serum liquid
  const liquidMat = new THREE.MeshPhysicalMaterial({
    color: 0x168f63,
    emissive: 0x0d593d,
    emissiveIntensity: 0.34,
    roughness: 0.14,
    metalness: 0.02,
    clearcoat: 0.8,
    envMap,
    envMapIntensity: 0.9,
  });
  const liquid = new THREE.Mesh(new THREE.CylinderGeometry(0.033, 0.033, 0.066, 22), liquidMat);
  liquid.position.y = -0.024;
  g.add(liquid);

  // Visible inner glass pipette dipping into serum
  const pipetteMat = new THREE.MeshPhysicalMaterial({
    color: 0xeafff6,
    roughness: 0.05,
    transparent: true,
    opacity: 0.55,
    envMap,
  });
  const pipette = new THREE.Mesh(new THREE.CylinderGeometry(0.0045, 0.0032, 0.082, 10), pipetteMat);
  pipette.position.y = -0.008;
  g.add(pipette);

  // Matte-satin printed paper label wrapped cleanly around cylinder wall
  const labelMat = new THREE.MeshStandardMaterial({
    map: labelTex ?? undefined,
    color: 0xffffff,
    roughness: 0.42,
    metalness: 0.02,
    envMap,
    envMapIntensity: 0.35,
  });
  const label = new THREE.Mesh(new THREE.CylinderGeometry(0.0408, 0.0408, 0.056, 28, 1, true), labelMat);
  label.position.y = -0.022;
  g.add(label);

  // Brushed champagne-gold metallic dropper collar + subtle ridge rings
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xe6c878,
    emissive: 0x4a3810,
    emissiveIntensity: 0.14,
    roughness: 0.2,
    metalness: 0.86,
    envMap,
    envMapIntensity: 1.5,
  });
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.0215, 0.0225, 0.02, 22), goldMat);
  collar.position.y = 0.052;
  g.add(collar);

  const collarRing = new THREE.Mesh(new THREE.TorusGeometry(0.022, 0.0022, 8, 22), goldMat);
  collarRing.rotation.x = Math.PI / 2;
  collarRing.position.y = 0.043;
  g.add(collarRing);

  // Sculpted silicone dropper bulb
  const bulbPts = [
    new THREE.Vector2(0.017, 0.061),
    new THREE.Vector2(0.014, 0.065),
    new THREE.Vector2(0.0135, 0.086),
    new THREE.Vector2(0.011, 0.094),
    new THREE.Vector2(0.005, 0.098),
    new THREE.Vector2(0.0, 0.099),
  ];
  const bulbMat = new THREE.MeshStandardMaterial({
    color: 0xf4f7f5,
    emissive: 0xcfdcd6,
    emissiveIntensity: 0.1,
    roughness: 0.52,
    metalness: 0.02,
    envMap,
    envMapIntensity: 0.4,
  });
  const bulb = new THREE.Mesh(new THREE.LatheGeometry(bulbPts, 20), bulbMat);
  g.add(bulb);

  g.rotation.z = -0.16;
  return g;
}

/** Realistic luxury moisturizer cream jar (frosted glass base, coral-rose chamber, gold ring, domed pearl lid, printed label). */
function createCreamJar(envMap: THREE.Texture | null): THREE.Group {
  const g = new THREE.Group();

  const labelTex = createLabelTexture((ctx, w, h) => {
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "#fff8f9");
    grad.addColorStop(1, "#fce8ec");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);

    ctx.fillStyle = "#d9b05b";
    ctx.fillRect(0, 8, w, 6);
    ctx.fillRect(0, h - 14, w, 6);

    for (const cx of [w * 0.25, w * 0.75]) {
      ctx.textAlign = "center";
      ctx.fillStyle = "#b53f5b";
      ctx.font = "800 42px system-ui, -apple-system, sans-serif";
      ctx.fillText("HYDRA", cx, 118);

      ctx.fillStyle = "#6e4652";
      ctx.font = "700 22px system-ui, -apple-system, sans-serif";
      ctx.fillText("BARRIER CREAM", cx, 162);

      ctx.fillStyle = "#c9768a";
      ctx.font = "600 17px system-ui, -apple-system, sans-serif";
      ctx.fillText("CERAMIDE + CICA", cx, 202);
    }
  });

  // Outer lathe-turned thick cosmetic jar body
  const jarPts = [
    new THREE.Vector2(0.0, -0.044),
    new THREE.Vector2(0.041, -0.044),
    new THREE.Vector2(0.05, -0.036),
    new THREE.Vector2(0.054, -0.018),
    new THREE.Vector2(0.054, 0.014),
    new THREE.Vector2(0.05, 0.018),
  ];
  const jarMat = new THREE.MeshPhysicalMaterial({
    color: 0xf27993,
    emissive: 0x6b1e32,
    emissiveIntensity: 0.18,
    roughness: 0.14,
    metalness: 0.04,
    clearcoat: 1.0,
    clearcoatRoughness: 0.08,
    envMap,
    envMapIntensity: 1.25,
  });
  const jarBody = new THREE.Mesh(new THREE.LatheGeometry(jarPts, 28), jarMat);
  g.add(jarBody);

  // Thick translucent acrylic bottom rim (signature luxury jar detail)
  const acrylicBaseMat = new THREE.MeshPhysicalMaterial({
    color: 0xfff2f5,
    roughness: 0.08,
    clearcoat: 1.0,
    transparent: true,
    opacity: 0.78,
    envMap,
    envMapIntensity: 1.3,
  });
  const acrylicBase = new THREE.Mesh(new THREE.CylinderGeometry(0.048, 0.042, 0.012, 24), acrylicBaseMat);
  acrylicBase.position.y = -0.041;
  g.add(acrylicBase);

  // Printed wrap label
  const labelMat = new THREE.MeshStandardMaterial({
    map: labelTex ?? undefined,
    color: 0xffffff,
    roughness: 0.36,
    metalness: 0.04,
    envMap,
    envMapIntensity: 0.4,
  });
  const label = new THREE.Mesh(new THREE.CylinderGeometry(0.0546, 0.0532, 0.036, 28, 1, true), labelMat);
  label.position.y = -0.008;
  g.add(label);

  // Champagne-gold bevelled collar ring
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xebc973,
    emissive: 0x523c0e,
    emissiveIntensity: 0.15,
    roughness: 0.18,
    metalness: 0.88,
    envMap,
    envMapIntensity: 1.55,
  });
  const trim = new THREE.Mesh(new THREE.TorusGeometry(0.0525, 0.0038, 10, 28), goldMat);
  trim.rotation.x = Math.PI / 2;
  trim.position.y = 0.017;
  g.add(trim);

  // Smooth domed pearl-white glossy screw lid
  const lidPts = [
    new THREE.Vector2(0.052, 0.018),
    new THREE.Vector2(0.0545, 0.022),
    new THREE.Vector2(0.0545, 0.038),
    new THREE.Vector2(0.049, 0.044),
    new THREE.Vector2(0.032, 0.046),
    new THREE.Vector2(0.0, 0.0465),
  ];
  const lidMat = new THREE.MeshPhysicalMaterial({
    color: 0xfbfdfc,
    emissive: 0xd4e2dd,
    emissiveIntensity: 0.12,
    roughness: 0.12,
    metalness: 0.04,
    clearcoat: 1.0,
    clearcoatRoughness: 0.06,
    envMap,
    envMapIntensity: 1.3,
  });
  const lid = new THREE.Mesh(new THREE.LatheGeometry(lidPts, 28), lidMat);
  g.add(lid);

  g.rotation.set(0.22, 0, 0.14);
  return g;
}

/** Realistic sculpted SPF 50+ sunscreen squeeze tube (circular cap -> smoothly flattened body -> embossed crimp seal + printed UV label). */
function createSunscreenTube(envMap: THREE.Texture | null): THREE.Group {
  const g = new THREE.Group();

  const tubeTex = createLabelTexture((ctx, w, h) => {
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "#f5a623");
    grad.addColorStop(0.22, "#ffca4b");
    grad.addColorStop(0.52, "#fff9eb");
    grad.addColorStop(1, "#fffcf5");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);

    // Emerald botanical stripe near lower-middle
    ctx.fillStyle = "#198064";
    ctx.fillRect(0, h * 0.72, w, 28);

    for (const cx of [w * 0.25, w * 0.75]) {
      // Sun icon
      ctx.save();
      ctx.translate(cx, 54);
      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(0, 0, 14, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 4;
      for (let i = 0; i < 8; i++) {
        const a = (i * Math.PI) / 4;
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * 19, Math.sin(a) * 19);
        ctx.lineTo(Math.cos(a) * 26, Math.sin(a) * 26);
        ctx.stroke();
      }
      ctx.restore();

      ctx.textAlign = "center";
      ctx.fillStyle = "#b85d00";
      ctx.font = "900 40px system-ui, -apple-system, sans-serif";
      ctx.fillText("SPF 50+", cx, 134);

      ctx.fillStyle = "#6e4e1c";
      ctx.font = "700 22px system-ui, -apple-system, sans-serif";
      ctx.fillText("PA++++  UV GEL", cx, 168);

      ctx.fillStyle = "#ffffff";
      ctx.font = "700 18px system-ui, -apple-system, sans-serif";
      ctx.fillText("CICA SUN", cx, h * 0.72 + 20);
    }
  }, 512, 256);

  // Smoothly tapered squeeze-tube geometry: round at cap end (bottom), flat pinched oval at crimp end (top)
  const tubeGeo = new THREE.CylinderGeometry(0.036, 0.022, 0.1, 28, 12, false);
  const pos = tubeGeo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const t = THREE.MathUtils.clamp((y + 0.05) / 0.1, 0, 1); // 0 = bottom (cap), 1 = top (crimp)
    const widthScale = THREE.MathUtils.lerp(1.0, 1.32, Math.pow(t, 0.8));
    const depthScale = THREE.MathUtils.lerp(1.0, 0.22, Math.pow(t, 1.15));
    pos.setXYZ(i, x * widthScale, y, z * depthScale);
  }
  tubeGeo.computeVertexNormals();

  const tubeMat = new THREE.MeshPhysicalMaterial({
    map: tubeTex ?? undefined,
    color: 0xffffff,
    roughness: 0.2,
    metalness: 0.03,
    clearcoat: 0.85,
    clearcoatRoughness: 0.12,
    envMap,
    envMapIntensity: 1.0,
  });
  const body = new THREE.Mesh(tubeGeo, tubeMat);
  body.position.y = 0.008;
  g.add(body);

  // Embossed flat crimp seal at top
  const crimpMat = new THREE.MeshStandardMaterial({
    color: 0xe69718,
    emissive: 0x5c3705,
    emissiveIntensity: 0.14,
    roughness: 0.28,
    metalness: 0.12,
    envMap,
    envMapIntensity: 0.8,
  });
  const crimp = new THREE.Mesh(new THREE.BoxGeometry(0.094, 0.011, 0.009), crimpMat);
  crimp.position.y = 0.062;
  g.add(crimp);

  // Glossy white flip-top cap with snap seam ring
  const capMat = new THREE.MeshPhysicalMaterial({
    color: 0xfbfdfc,
    emissive: 0xd6e4df,
    emissiveIntensity: 0.1,
    roughness: 0.16,
    metalness: 0.04,
    clearcoat: 0.95,
    clearcoatRoughness: 0.08,
    envMap,
    envMapIntensity: 1.15,
  });
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.0225, 0.0245, 0.028, 22), capMat);
  cap.position.y = -0.056;
  g.add(cap);

  const capSeam = new THREE.Mesh(
    new THREE.TorusGeometry(0.0238, 0.0014, 6, 22),
    new THREE.MeshStandardMaterial({ color: 0xcbd5d2, roughness: 0.4 }),
  );
  capSeam.rotation.x = Math.PI / 2;
  capSeam.position.y = -0.058;
  g.add(capSeam);

  g.rotation.z = 0.18;
  return g;
}

function disposeMaterial(mat: THREE.Material) {
  const rec = mat as unknown as Record<string, unknown>;
  for (const key of Object.keys(rec)) {
    const val = rec[key];
    if (val && typeof val === "object" && "isTexture" in val && typeof (val as THREE.Texture).dispose === "function") {
      (val as THREE.Texture).dispose();
    }
  }
  mat.dispose();
}

function disposeObject3D(root: THREE.Object3D) {
  root.traverse((obj) => {
    const skinned = obj as THREE.SkinnedMesh;
    if (skinned.isSkinnedMesh && skinned.skeleton) {
      skinned.skeleton.dispose();
    }
    const mesh = obj as THREE.Mesh;
    if (mesh.geometry) {
      mesh.geometry.dispose();
    }
    const mat = mesh.material;
    if (Array.isArray(mat)) {
      for (const m of mat) disposeMaterial(m);
    } else if (mat) {
      disposeMaterial(mat);
    }
  });
}

function isDarkTheme(): boolean {
  if (typeof document === "undefined") return false;
  return document.documentElement.getAttribute("data-theme") === "dark";
}

function computeModelBounds(model: THREE.Object3D): THREE.Box3 {
  model.updateMatrixWorld(true);
  const box = new THREE.Box3();
  model.traverse((obj) => {
    if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
      const skinned = obj as THREE.SkinnedMesh;
      skinned.computeBoundingBox();
      if (skinned.boundingBox) {
        box.union(skinned.boundingBox.clone().applyMatrix4(skinned.matrixWorld));
      }
    }
  });
  const size = new THREE.Vector3();
  box.getSize(size);
  if (box.isEmpty() || size.y < 0.05) {
    box.setFromObject(model);
  }
  return box;
}

export default function CicaCanvas3D({
  mood,
  isTyping = false,
  overrideClip = null,
  overrideNonce = 0,
  facingYaw = 0,
  spinYaw = 0,
  spinPitch = 0,
  flightRef,
  reducedMotion,
  onReady,
  onError,
}: CicaCanvas3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const moodRef = useRef<CicaMood>(mood);
  const isTypingRef = useRef<boolean>(isTyping);
  const reducedMotionRef = useRef<boolean>(reducedMotion);
  const facingYawRef = useRef<number>(facingYaw);
  const spinYawRef = useRef<number>(spinYaw);
  const spinPitchRef = useRef<number>(spinPitch);
  const flightSourceRef = useRef<MutableRefObject<CicaFlightTelemetry> | undefined>(flightRef);
  flightSourceRef.current = flightRef;
  const callbacksRef = useRef({ onReady, onError });
  callbacksRef.current = { onReady, onError };

  const playClipRef = useRef<((clip: CicaClipName, loop: "once" | "repeat", paused: boolean) => void) | null>(null);
  const lastOverrideNonceRef = useRef<number>(overrideNonce);

  useEffect(() => {
    facingYawRef.current = facingYaw;
  }, [facingYaw]);

  useEffect(() => {
    spinYawRef.current = spinYaw;
    spinPitchRef.current = spinPitch;
  }, [spinYaw, spinPitch]);

  useEffect(() => {
    moodRef.current = mood;
    isTypingRef.current = isTyping;
    reducedMotionRef.current = reducedMotion;
    const sel = selectCicaClip({ mood, isTyping, reducedMotion });
    playClipRef.current?.(sel.clip, sel.loop, sel.paused);
  }, [mood, isTyping, reducedMotion]);

  useEffect(() => {
    if (overrideNonce === lastOverrideNonceRef.current || !overrideClip) return;
    lastOverrideNonceRef.current = overrideNonce;
    if (!reducedMotionRef.current) {
      playClipRef.current?.(overrideClip, "once", false);
    }
  }, [overrideClip, overrideNonce]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let cancelled = false;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: "high-performance",
      });
    } catch {
      callbacksRef.current.onError?.("webgl");
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = 1.24;
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    renderer.domElement.style.display = "block";
    renderer.domElement.style.pointerEvents = "none";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();

    const width = Math.max(container.clientWidth, 1);
    const height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);

    const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 20);
    camera.position.set(0, 0.72, 2.85);
    camera.lookAt(0, 0.67, 0);

    // 3-point sculptural lighting tuned for lush, vivid chibi colors & clear 3D volume
    const hemiLight = new THREE.HemisphereLight(0xfffef8, 0xb9e5d5, 1.42);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfffef6, 2.25);
    keyLight.position.set(2.2, 3.0, 2.3);
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xe4fbf3, 0.92);
    fillLight.position.set(-2.4, 1.2, 1.5);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x3ecfa6, 1.6);
    rimLight.position.set(-1.1, 2.2, -2.4);
    scene.add(rimLight);

    const applyThemeLighting = () => {
      if (isDarkTheme()) {
        hemiLight.color.setHex(0xeefdf7);
        hemiLight.groundColor.setHex(0x1b3738);
        hemiLight.intensity = 1.32;
        keyLight.intensity = 2.3;
        fillLight.intensity = 0.86;
        rimLight.intensity = 1.8;
      } else {
        hemiLight.color.setHex(0xfffef8);
        hemiLight.groundColor.setHex(0xb9e5d5);
        hemiLight.intensity = 1.42;
        keyLight.intensity = 2.25;
        fillLight.intensity = 0.92;
        rimLight.intensity = 1.6;
      }
    };
    applyThemeLighting();

    const themeObserver = new MutationObserver(applyThemeLighting);
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });

    // Soft glowing floating aura under Cica's feet
    const glowTex = createGlowDiscTexture();
    const glowGeo = new THREE.PlaneGeometry(1.05, 1.05);
    const glowMat = new THREE.MeshBasicMaterial({
      map: glowTex ?? undefined,
      color: 0xffffff,
      transparent: true,
      opacity: glowTex ? 0.95 : 0.16,
      depthWrite: false,
    });
    const glowMesh = new THREE.Mesh(glowGeo, glowMat);
    glowMesh.rotation.x = -Math.PI / 2;
    glowMesh.position.y = 0.01;
    scene.add(glowMesh);

    // Studio softbox reflection environment for realistic glass, gold & clearcoat highlights on the skincare items
    const pmremGenerator = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const studioEnvRT = pmremGenerator.fromScene(roomEnv, 0.04);
    const studioEnvTex = studioEnvRT.texture;
    roomEnv.dispose();
    pmremGenerator.dispose();

    // 3 realistic mini 3D skincare products orbiting Cica (Serum, Cream Jar, Sunscreen Tube)
    const ORBIT_RADIUS_X = 0.46;
    const ORBIT_RADIUS_Z = 0.42;
    const skincareOrbitGroup = new THREE.Group();
    scene.add(skincareOrbitGroup);

    const skincareItems: {
      pivot: THREE.Group;
      baseAngle: number;
      baseY: number;
      bobPhase: number;
      spinSpeed: number;
    }[] = [
      { pivot: createSerumBottle(studioEnvTex), baseAngle: 0, baseY: 0.72, bobPhase: 0, spinSpeed: 1.05 },
      { pivot: createCreamJar(studioEnvTex), baseAngle: (Math.PI * 2) / 3, baseY: 0.46, bobPhase: 2.1, spinSpeed: -0.9 },
      { pivot: createSunscreenTube(studioEnvTex), baseAngle: (Math.PI * 4) / 3, baseY: 0.62, bobPhase: 4.2, spinSpeed: 0.95 },
    ];
    for (const item of skincareItems) {
      item.pivot.scale.setScalar(1.24);
      skincareOrbitGroup.add(item.pivot);
    }
    let orbitAngle = 0;

    const modelGroup = new THREE.Group();
    scene.add(modelGroup);

    let mixer: THREE.AnimationMixer | null = null;
    const actions = new Map<CicaClipName, THREE.AnimationAction>();
    let activeAction: THREE.AnimationAction | null = null;
    let activeClipName: CicaClipName = "Cica Idle";
    let headBone: THREE.Object3D | null = null;
    let neckBone: THREE.Object3D | null = null;
    const morphMeshes: THREE.Mesh[] = [];

    // Gaze tracking from global window mouse so Cica looks toward the user across the whole page!
    const preGazeQuats = new Map<THREE.Object3D, THREE.Quaternion>();
    let hasGazeOffset = false;
    const gazeTarget = { yaw: 0, pitch: 0 };
    const gazeCurrent = { yaw: 0, pitch: 0 };
    const tempEuler = new THREE.Euler(0, 0, 0, "YXZ");
    const tempQuat = new THREE.Quaternion();
    let currentFacingYaw = 0;
    let currentPitch = 0;
    let currentRoll = 0;

    // Lightweight blink fallback only for clips that don't have baked morph tracks (Wave, Nod)
    let blinkTimer: number | null = null;
    let blinkElapsed = -1;
    const BLINK_DURATION = 0.2;

    const scheduleFallbackBlink = () => {
      if (blinkTimer !== null) {
        window.clearTimeout(blinkTimer);
        blinkTimer = null;
      }
      if (cancelled || reducedMotionRef.current) return;
      blinkTimer = window.setTimeout(() => {
        if (cancelled || reducedMotionRef.current) return;
        if (CLIPS_WITHOUT_MORPHS.has(activeClipName)) {
          blinkElapsed = 0;
        }
        scheduleFallbackBlink();
      }, computeNextBlinkDelayMs(Math.random()));
    };

    const playClip = (clipName: CicaClipName, loop: "once" | "repeat", paused: boolean) => {
      const next = actions.get(clipName) ?? actions.get("Cica Idle") ?? null;
      if (!next) return;

      if (paused) {
        actions.forEach((a) => {
          if (a !== next) a.stop();
        });
        next.reset();
        next.enabled = true;
        next.setEffectiveWeight(1);
        next.setEffectiveTimeScale(0);
        next.play();
        activeAction = next;
        activeClipName = clipName;
        return;
      }

      if (activeAction === next && loop === "repeat" && next.isRunning() && next.getEffectiveTimeScale() !== 0) {
        return;
      }

      const prev = activeAction;
      next.reset();
      next.enabled = true;
      next.setEffectiveTimeScale(1);
      next.setEffectiveWeight(1);
      if (loop === "once") {
        next.setLoop(THREE.LoopOnce, 1);
        next.clampWhenFinished = true;
      } else {
        next.setLoop(THREE.LoopRepeat, Infinity);
        next.clampWhenFinished = false;
      }

      if (prev && prev !== next) {
        prev.fadeOut(FADE_DURATION);
        next.fadeIn(FADE_DURATION).play();
      } else {
        next.fadeIn(0.22).play();
      }
      activeAction = next;
      activeClipName = clipName;
    };
    playClipRef.current = playClip;

    const onWindowPointerMove = (e: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.4;
      const dx = THREE.MathUtils.clamp((e.clientX - cx) / 360, -1, 1);
      const dy = THREE.MathUtils.clamp((e.clientY - cy) / 360, -1, 1);
      gazeTarget.yaw = dx * 0.22;
      gazeTarget.pitch = dy * 0.12;
    };

    window.addEventListener("pointermove", onWindowPointerMove, { passive: true });

    const loader = new GLTFLoader();
    loader.load(
      MODEL_URL,
      (gltf) => {
        if (cancelled) {
          disposeObject3D(gltf.scene);
          return;
        }

        const root = gltf.scene;
        root.traverse((obj) => {
          if ((obj as THREE.Mesh).isMesh) {
            const mesh = obj as THREE.Mesh;
            mesh.frustumCulled = false;
            if (mesh.morphTargetDictionary && mesh.morphTargetInfluences) {
              morphMeshes.push(mesh);
            }
            const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
            for (const mat of mats) {
              if (mat && (mat as THREE.MeshStandardMaterial).isMeshStandardMaterial) {
                const std = mat as THREE.MeshStandardMaterial;
                std.roughness = Math.min(std.roughness, 0.78);
                std.customProgramCacheKey = () => "cica-vibrant-v6";
                std.onBeforeCompile = (shader) => {
                  shader.fragmentShader = shader.fragmentShader.replace(
                    "#include <map_fragment>",
                    `#include <map_fragment>
                    float cicaLuma = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
                    vec3 cicaSat = max(mix(vec3(cicaLuma), diffuseColor.rgb, 1.34), vec3(0.0));
                    diffuseColor.rgb = clamp(pow(cicaSat, vec3(0.95)) * 1.06, 0.0, 1.0);`,
                  );
                };
                std.needsUpdate = true;
              }
            }
          }
          if (isCicaHeadBoneName(obj.name)) {
            headBone = obj;
          } else if (obj.name === "Neck" || obj.name === "mixamorigNeck" || obj.name === "mixamorig:Neck") {
            neckBone = obj;
          }
        });

        modelGroup.add(root);

        const bounds = computeModelBounds(root);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        bounds.getSize(size);
        bounds.getCenter(center);

        if (size.y > 0.001) {
          const scale = TARGET_HEIGHT / size.y;
          root.scale.multiplyScalar(scale);
          root.position.set(-center.x * scale, -bounds.min.y * scale, -center.z * scale);
        }

        mixer = new THREE.AnimationMixer(root);
        for (const clip of gltf.animations) {
          const name = clip.name as CicaClipName;
          actions.set(name, mixer.clipAction(clip));
        }

        mixer.addEventListener("finished", (event) => {
          const finishedAction = (event as unknown as { action?: THREE.AnimationAction }).action;
          if (finishedAction && finishedAction === activeAction) {
            const fallback = selectCicaClip({
              mood: moodRef.current === "greeting" || moodRef.current === "replied" ? "idle" : moodRef.current,
              isTyping: isTypingRef.current,
              reducedMotion: reducedMotionRef.current,
            });
            playClip(fallback.clip, fallback.loop, fallback.paused);
          }
        });

        const initial = selectCicaClip({
          mood: moodRef.current,
          isTyping: isTypingRef.current,
          reducedMotion: reducedMotionRef.current,
        });
        playClip(initial.clip, initial.loop, initial.paused);
        scheduleFallbackBlink();
        callbacksRef.current.onReady?.();
      },
      undefined,
      () => {
        if (!cancelled) {
          callbacksRef.current.onError?.("load");
        }
      },
    );

    const resizeObserver = new ResizeObserver(() => {
      if (cancelled) return;
      const w = Math.max(container.clientWidth, 1);
      const h = Math.max(container.clientHeight, 1);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
    });
    resizeObserver.observe(container);

    const clock = new THREE.Clock();
    let rafId = 0;

    const animate = () => {
      if (cancelled) return;
      rafId = window.requestAnimationFrame(animate);

      const delta = Math.min(clock.getDelta(), 0.05);
      const elapsed = clock.elapsedTime;

      if (hasGazeOffset) {
        preGazeQuats.forEach((q, b) => b.quaternion.copy(q));
        hasGazeOffset = false;
      }

      if (mixer) {
        mixer.update(delta);
      }

      // Read live 60fps flight velocity & altitude buoyancy without triggering React re-renders
      const flight = flightSourceRef.current?.current ?? { vx: 0, vy: 0, bob: 0 };
      const speedMag = Math.hypot(flight.vx, flight.vy);
      const bankRollGoal = reducedMotionRef.current ? 0 : THREE.MathUtils.clamp(-flight.vx * 0.00052, -0.22, 0.22);
      const flightPitchGoal = reducedMotionRef.current
        ? 0
        : THREE.MathUtils.clamp(speedMag * 0.00028 + flight.vy * 0.00022, -0.14, 0.16);
      const flightYawOffset = reducedMotionRef.current ? 0 : THREE.MathUtils.clamp(flight.vx * 0.0014, -0.42, 0.42);

      // Smoothly combine flight facing yaw + velocity banking/pitch + interactive 360° user spin
      const targetYaw = (reducedMotionRef.current ? 0 : facingYawRef.current + flightYawOffset) + spinYawRef.current;
      const targetPitch = spinPitchRef.current + flightPitchGoal;
      const rotLerp = Math.min(1, delta * 7.5);
      currentFacingYaw = THREE.MathUtils.lerp(currentFacingYaw, targetYaw, rotLerp);
      currentPitch = THREE.MathUtils.lerp(currentPitch, targetPitch, rotLerp);
      currentRoll = THREE.MathUtils.lerp(currentRoll, bankRollGoal, rotLerp);
      modelGroup.rotation.y = currentFacingYaw;
      modelGroup.rotation.x = currentPitch;
      modelGroup.rotation.z = currentRoll;

      // Subtle internal 3D altitude lift & reactive ground halo (shrinks & softens as Cica rises)
      const altitudeLift = reducedMotionRef.current ? 0 : (flight.bob + 1) * 0.032;
      modelGroup.position.y = altitudeLift;
      const haloScale = THREE.MathUtils.lerp(1.12, 0.78, (flight.bob + 1) * 0.5);
      glowMesh.scale.set(haloScale, haloScale, 1);
      glowMat.opacity = glowTex ? THREE.MathUtils.lerp(0.95, 0.46, (flight.bob + 1) * 0.5) : 0.16;

      // Animate 3 mini 3D skincare products floating in orbit around Cica
      if (reducedMotionRef.current) {
        skincareOrbitGroup.visible = false;
      } else {
        skincareOrbitGroup.visible = true;
        const isThinking = moodRef.current === "thinking";
        const orbitSpeed = isThinking ? 1.75 : 0.68;
        orbitAngle += delta * orbitSpeed;

        for (const item of skincareItems) {
          const theta = orbitAngle + item.baseAngle;
          const bobAmp = isThinking ? 0.085 : 0.055;
          const bobFreq = isThinking ? 3.2 : 1.9;
          item.pivot.position.set(
            Math.cos(theta) * ORBIT_RADIUS_X,
            item.baseY + altitudeLift + Math.sin(elapsed * bobFreq + item.bobPhase) * bobAmp,
            Math.sin(theta) * ORBIT_RADIUS_Z,
          );
          item.pivot.rotation.y = elapsed * item.spinSpeed + item.bobPhase;
        }
      }

      // Gentle cursor gaze on Neck + Head without compounding
      if (!reducedMotionRef.current && (headBone || neckBone)) {
        if (headBone) preGazeQuats.set(headBone, headBone.quaternion.clone());
        if (neckBone) preGazeQuats.set(neckBone, neckBone.quaternion.clone());
        hasGazeOffset = true;

        const smooth = Math.min(1, delta * 5);
        gazeCurrent.yaw = THREE.MathUtils.lerp(gazeCurrent.yaw, gazeTarget.yaw, smooth);
        gazeCurrent.pitch = THREE.MathUtils.lerp(gazeCurrent.pitch, gazeTarget.pitch, smooth);

        if (neckBone) {
          tempEuler.set(gazeCurrent.pitch * 0.35, gazeCurrent.yaw * 0.35, 0, "YXZ");
          tempQuat.setFromEuler(tempEuler);
          neckBone.quaternion.multiply(tempQuat);
        }
        if (headBone) {
          tempEuler.set(gazeCurrent.pitch * 0.65, gazeCurrent.yaw * 0.65, 0, "YXZ");
          tempQuat.setFromEuler(tempEuler);
          headBone.quaternion.multiply(tempQuat);
        }
      }

      // Gentle Blink + Smile only on the 2 clips that don't bake their own morph tracks (Wave, Nod)
      if (morphMeshes.length > 0 && CLIPS_WITHOUT_MORPHS.has(activeClipName)) {
        let blinkVal = 0;
        if (!reducedMotionRef.current && blinkElapsed >= 0) {
          blinkElapsed += delta;
          if (blinkElapsed >= BLINK_DURATION) {
            blinkElapsed = -1;
          } else {
            blinkVal = Math.sin((blinkElapsed / BLINK_DURATION) * Math.PI);
          }
        }
        const smileGoal = activeClipName === "Cica Wave" ? 0.65 : 0.35;
        for (const mesh of morphMeshes) {
          const dict = mesh.morphTargetDictionary;
          const inf = mesh.morphTargetInfluences;
          if (!dict || !inf) continue;
          if (dict.Blink !== undefined) inf[dict.Blink] = blinkVal;
          if (dict.EyeSmile !== undefined) {
            inf[dict.EyeSmile] = THREE.MathUtils.lerp(inf[dict.EyeSmile] ?? 0, smileGoal * (1 - blinkVal * 0.8), Math.min(1, delta * 8));
          }
          if (dict.MouthSmile !== undefined) {
            inf[dict.MouthSmile] = THREE.MathUtils.lerp(inf[dict.MouthSmile] ?? 0, smileGoal, Math.min(1, delta * 8));
          }
        }
      }

      renderer.render(scene, camera);
    };
    rafId = window.requestAnimationFrame(animate);

    return () => {
      cancelled = true;
      playClipRef.current = null;
      if (blinkTimer !== null) window.clearTimeout(blinkTimer);
      window.cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      themeObserver.disconnect();
      window.removeEventListener("pointermove", onWindowPointerMove);
      mixer?.stopAllAction();
      disposeObject3D(scene);
      studioEnvRT.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  return <div ref={containerRef} className="h-full w-full" />;
}
