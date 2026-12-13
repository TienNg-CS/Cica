"use client";

import { useEffect, useRef, type MutableRefObject } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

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

/** Mini 3D dropper serum bottle (emerald glass + white label + deep-green rubber dropper). */
function createSerumBottle(): THREE.Group {
  const g = new THREE.Group();

  const glassMat = new THREE.MeshStandardMaterial({
    color: 0x1ea878,
    emissive: 0x0b5239,
    emissiveIntensity: 0.28,
    roughness: 0.18,
    metalness: 0.12,
  });
  const labelMat = new THREE.MeshStandardMaterial({
    color: 0xfdfef9,
    emissive: 0xdbeee4,
    emissiveIntensity: 0.12,
    roughness: 0.42,
    metalness: 0.02,
  });
  const collarMat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.22,
    metalness: 0.1,
  });
  const bulbMat = new THREE.MeshStandardMaterial({
    color: 0x116b4c,
    emissive: 0x073827,
    emissiveIntensity: 0.22,
    roughness: 0.36,
    metalness: 0.05,
  });

  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.038, 0.088, 18), glassMat);
  body.position.y = -0.018;
  g.add(body);

  const shoulder = new THREE.Mesh(new THREE.SphereGeometry(0.036, 16, 12), glassMat);
  shoulder.scale.set(1, 0.52, 1);
  shoulder.position.y = 0.026;
  g.add(shoulder);

  const label = new THREE.Mesh(new THREE.CylinderGeometry(0.0385, 0.0392, 0.044, 18), labelMat);
  label.position.y = -0.02;
  g.add(label);

  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.024, 0.02, 14), collarMat);
  collar.position.y = 0.048;
  g.add(collar);

  const bulb = new THREE.Mesh(new THREE.CapsuleGeometry(0.013, 0.022, 8, 12), bulbMat);
  bulb.position.y = 0.072;
  g.add(bulb);

  g.rotation.z = -0.18;
  return g;
}

/** Mini 3D moisturizer cream jar (coral-rose body + gold trim ring + pearl white lid). */
function createCreamJar(): THREE.Group {
  const g = new THREE.Group();

  const jarMat = new THREE.MeshStandardMaterial({
    color: 0xf47c92,
    emissive: 0x7d2136,
    emissiveIntensity: 0.24,
    roughness: 0.24,
    metalness: 0.08,
  });
  const lidMat = new THREE.MeshStandardMaterial({
    color: 0xf9fbfa,
    emissive: 0xd9e8e2,
    emissiveIntensity: 0.14,
    roughness: 0.22,
    metalness: 0.08,
  });
  const goldMat = new THREE.MeshStandardMaterial({
    color: 0xf4c542,
    emissive: 0x7d5808,
    emissiveIntensity: 0.2,
    roughness: 0.22,
    metalness: 0.65,
  });

  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.052, 0.046, 0.056, 20), jarMat);
  base.position.y = -0.012;
  g.add(base);

  const trim = new THREE.Mesh(new THREE.TorusGeometry(0.052, 0.0042, 8, 24), goldMat);
  trim.rotation.x = Math.PI / 2;
  trim.position.y = 0.016;
  g.add(trim);

  const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.053, 0.053, 0.024, 20), lidMat);
  lid.position.y = 0.029;
  g.add(lid);

  g.rotation.set(0.18, 0, 0.15);
  return g;
}

/** Mini 3D sunscreen/cleanser squeeze tube (sunny amber-gold body + white band + flip cap). */
function createSunscreenTube(): THREE.Group {
  const g = new THREE.Group();

  const tubeMat = new THREE.MeshStandardMaterial({
    color: 0xf5b126,
    emissive: 0x875206,
    emissiveIntensity: 0.24,
    roughness: 0.26,
    metalness: 0.06,
  });
  const crimpMat = new THREE.MeshStandardMaterial({
    color: 0xd98f10,
    emissive: 0x6e4104,
    emissiveIntensity: 0.2,
    roughness: 0.34,
    metalness: 0.08,
  });
  const capMat = new THREE.MeshStandardMaterial({
    color: 0xf9fbfa,
    emissive: 0xdbe9e4,
    emissiveIntensity: 0.12,
    roughness: 0.26,
    metalness: 0.06,
  });
  const stripeMat = new THREE.MeshStandardMaterial({
    color: 0x1b8568,
    emissive: 0x0c4535,
    emissiveIntensity: 0.22,
    roughness: 0.3,
    metalness: 0.05,
  });

  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.023, 0.025, 0.026, 16), capMat);
  cap.position.y = -0.056;
  g.add(cap);

  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.022, 0.094, 16), tubeMat);
  body.scale.set(1.18, 1, 0.62);
  body.position.y = 0.003;
  g.add(body);

  const stripe = new THREE.Mesh(new THREE.CylinderGeometry(0.0315, 0.0275, 0.022, 16), stripeMat);
  stripe.scale.set(1.22, 1, 0.67);
  stripe.position.y = -0.002;
  g.add(stripe);

  const crimp = new THREE.Mesh(new THREE.BoxGeometry(0.086, 0.011, 0.011), crimpMat);
  crimp.position.y = 0.053;
  g.add(crimp);

  g.rotation.z = 0.2;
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

    // 3 cute mini 3D skincare products orbiting Cica (Serum, Cream Jar, Sunscreen Tube)
    const ORBIT_RADIUS = 0.44;
    const skincareOrbitGroup = new THREE.Group();
    scene.add(skincareOrbitGroup);

    const skincareItems: {
      pivot: THREE.Group;
      baseAngle: number;
      baseY: number;
      bobPhase: number;
      spinSpeed: number;
    }[] = [
      { pivot: createSerumBottle(), baseAngle: 0, baseY: 0.72, bobPhase: 0, spinSpeed: 1.15 },
      { pivot: createCreamJar(), baseAngle: (Math.PI * 2) / 3, baseY: 0.48, bobPhase: 2.1, spinSpeed: -0.95 },
      { pivot: createSunscreenTube(), baseAngle: (Math.PI * 4) / 3, baseY: 0.62, bobPhase: 4.2, spinSpeed: 1.05 },
    ];
    for (const item of skincareItems) {
      item.pivot.scale.setScalar(1.08);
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
            Math.cos(theta) * ORBIT_RADIUS,
            item.baseY + altitudeLift + Math.sin(elapsed * bobFreq + item.bobPhase) * bobAmp,
            Math.sin(theta) * ORBIT_RADIUS,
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
      renderer.dispose();
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement);
      }
    };
  }, []);

  return <div ref={containerRef} className="h-full w-full" />;
}
