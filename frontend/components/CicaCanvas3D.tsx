"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

import {
  CICA_EXPRESSION_KEYS,
  computeNextBlinkDelayMs,
  isCicaHeadBoneName,
  isClickNotDrag,
  selectBodyClip,
  selectFacialExpression,
  type CicaBodyClip,
  type CicaMood,
  type PointerPoint,
} from "@/lib/cicaState";

export interface CicaCanvas3DProps {
  mood: CicaMood;
  waveNonce: number;
  isTyping?: boolean;
  reducedMotion: boolean;
  onReady?: () => void;
  onError?: (reason: string) => void;
  onUserWave?: () => void;
}

const MODEL_URL = "/models/cica.glb";
const TARGET_HEIGHT = 1.32;
const FADE_DURATION = 0.3;

function createShadowTexture(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const grad = ctx.createRadialGradient(size / 2, size / 2, 4, size / 2, size / 2, size / 2);
  grad.addColorStop(0, "rgba(18, 45, 40, 0.28)");
  grad.addColorStop(0.55, "rgba(18, 45, 40, 0.10)");
  grad.addColorStop(1, "rgba(18, 45, 40, 0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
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
        const b = skinned.boundingBox.clone().applyMatrix4(skinned.matrixWorld);
        box.union(b);
      }
    }
  });
  const size = new THREE.Vector3();
  box.getSize(size);
  if (box.isEmpty() || size.y < 0.05) {
    box.setFromObject(model);
    box.getSize(size);
    if (size.y < 0.05) {
      const boneBox = new THREE.Box3();
      const pos = new THREE.Vector3();
      model.traverse((obj) => {
        if ((obj as THREE.Bone).isBone) {
          obj.getWorldPosition(pos);
          boneBox.expandByPoint(pos);
        }
      });
      if (!boneBox.isEmpty()) {
        boneBox.min.y = Math.min(boneBox.min.y, 0);
        return boneBox;
      }
    }
  }
  return box;
}

/**
 * Builds a relaxed standing base clip from the first frame of Wave_One_Hand
 * so Cica always rests in a natural standing pose instead of the raw A-pose.
 */
function createStandingIdleClip(waveClip: THREE.AnimationClip): THREE.AnimationClip {
  const tracks: THREE.KeyframeTrack[] = [];
  for (const track of waveClip.tracks) {
    const stride = track.getValueSize();
    const firstVal = Array.from(track.values.slice(0, stride));
    if (track instanceof THREE.QuaternionKeyframeTrack) {
      tracks.push(new THREE.QuaternionKeyframeTrack(track.name, [0, 1], [...firstVal, ...firstVal]));
    } else if (track instanceof THREE.VectorKeyframeTrack) {
      tracks.push(new THREE.VectorKeyframeTrack(track.name, [0, 1], [...firstVal, ...firstVal]));
    }
  }
  return new THREE.AnimationClip("StandingIdle", 1, tracks);
}

function applyBoneEulerOffset(
  bone: THREE.Object3D | null,
  x: number,
  y: number,
  z: number,
  euler: THREE.Euler,
  quat: THREE.Quaternion,
) {
  if (!bone) return;
  if (Math.abs(x) < 0.0002 && Math.abs(y) < 0.0002 && Math.abs(z) < 0.0002) return;
  euler.set(x, y, z, "YXZ");
  quat.setFromEuler(euler);
  bone.quaternion.multiply(quat);
}

export default function CicaCanvas3D({
  mood,
  waveNonce,
  isTyping = false,
  reducedMotion,
  onReady,
  onError,
  onUserWave,
}: CicaCanvas3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const moodRef = useRef<CicaMood>(mood);
  const isTypingRef = useRef<boolean>(isTyping);
  const reducedMotionRef = useRef<boolean>(reducedMotion);
  const callbacksRef = useRef({ onReady, onError, onUserWave });
  callbacksRef.current = { onReady, onError, onUserWave };

  const playBodyClipRef = useRef<
    ((clip: CicaBodyClip | null, loop: "once" | "repeat", clampWhenFinished: boolean) => void) | null
  >(null);
  const triggerNodRef = useRef<(() => void) | null>(null);
  const syncBlinkTimerRef = useRef<(() => void) | null>(null);
  const lastWaveNonceRef = useRef<number>(waveNonce);

  useEffect(() => {
    const prevMood = moodRef.current;
    moodRef.current = mood;
    const { clip, loop, clampWhenFinished } = selectBodyClip(mood, reducedMotionRef.current);
    playBodyClipRef.current?.(clip, loop, clampWhenFinished);
    if (mood === "replied" && prevMood !== "replied" && !reducedMotionRef.current) {
      triggerNodRef.current?.();
    }
  }, [mood]);

  useEffect(() => {
    isTypingRef.current = isTyping;
  }, [isTyping]);

  useEffect(() => {
    reducedMotionRef.current = reducedMotion;
    const { clip, loop, clampWhenFinished } = selectBodyClip(moodRef.current, reducedMotion);
    playBodyClipRef.current?.(clip, loop, clampWhenFinished);
    syncBlinkTimerRef.current?.();
  }, [reducedMotion]);

  useEffect(() => {
    if (waveNonce === lastWaveNonceRef.current) return;
    lastWaveNonceRef.current = waveNonce;
    if (!reducedMotionRef.current) {
      playBodyClipRef.current?.("Wave_One_Hand", "once", true);
    }
  }, [waveNonce]);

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
    renderer.toneMappingExposure = 1.16;
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    renderer.domElement.style.display = "block";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();

    const width = Math.max(container.clientWidth, 1);
    const height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);

    const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 20);
    camera.position.set(0, 0.75, 2.86);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableZoom = false;
    controls.enablePan = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minPolarAngle = Math.PI * 0.34;
    controls.maxPolarAngle = Math.PI * 0.56;
    controls.target.set(0, 0.68, 0);
    controls.update();
    // OrbitControls sets touchAction="none" in its constructor; re-allow vertical page scroll on touch devices.
    renderer.domElement.style.touchAction = "pan-y";

    // 3-point studio lighting + soft hemisphere fill tuned for vibrant, clean colors
    const hemiLight = new THREE.HemisphereLight(0xffffff, 0xcbe3da, 1.55);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfffdf8, 1.75);
    keyLight.position.set(1.8, 2.8, 2.5);
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xe6faf3, 0.85);
    fillLight.position.set(-2.0, 1.4, 1.8);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x5fc2a6, 1.05);
    rimLight.position.set(-0.8, 2.0, -2.2);
    scene.add(rimLight);

    const applyThemeLighting = () => {
      if (isDarkTheme()) {
        hemiLight.color.setHex(0xe8fbf4);
        hemiLight.groundColor.setHex(0x1b3435);
        hemiLight.intensity = 1.35;
        keyLight.intensity = 1.9;
        fillLight.intensity = 0.78;
        rimLight.intensity = 1.35;
      } else {
        hemiLight.color.setHex(0xffffff);
        hemiLight.groundColor.setHex(0xcbe3da);
        hemiLight.intensity = 1.55;
        keyLight.intensity = 1.75;
        fillLight.intensity = 0.85;
        rimLight.intensity = 1.05;
      }
    };
    applyThemeLighting();

    const themeObserver = new MutationObserver(applyThemeLighting);
    themeObserver.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });

    // Soft contact shadow disc under Cica's feet
    const shadowTex = createShadowTexture();
    const shadowGeo = new THREE.PlaneGeometry(0.95, 0.95);
    const shadowMat = new THREE.MeshBasicMaterial({
      map: shadowTex ?? undefined,
      color: shadowTex ? 0xffffff : 0x1a3a35,
      transparent: true,
      opacity: shadowTex ? 0.9 : 0.14,
      depthWrite: false,
    });
    const shadowMesh = new THREE.Mesh(shadowGeo, shadowMat);
    shadowMesh.rotation.x = -Math.PI / 2;
    shadowMesh.position.y = 0.002;
    scene.add(shadowMesh);

    const modelGroup = new THREE.Group();
    scene.add(modelGroup);

    let mixer: THREE.AnimationMixer | null = null;
    let bodyActions: Partial<Record<CicaBodyClip, THREE.AnimationAction>> = {};
    let idleAction: THREE.AnimationAction | null = null;
    let activeBodyAction: THREE.AnimationAction | null = null;
    let fadingBodyAction: THREE.AnimationAction | null = null;
    const morphMeshes: THREE.Mesh[] = [];
    let blinkElapsed = -1;
    const BLINK_DURATION = 0.2;

    // Rig bone references for smooth procedural life
    const bones: {
      head: THREE.Object3D | null;
      neck: THREE.Object3D | null;
      spine1: THREE.Object3D | null;
      spine2: THREE.Object3D | null;
      leftShoulder: THREE.Object3D | null;
      rightShoulder: THREE.Object3D | null;
      rightArm: THREE.Object3D | null;
      rightForeArm: THREE.Object3D | null;
    } = {
      head: null,
      neck: null,
      spine1: null,
      spine2: null,
      leftShoulder: null,
      rightShoulder: null,
      rightArm: null,
      rightForeArm: null,
    };

    let blinkTimer: number | null = null;
    let doubleBlinkTimer: number | null = null;

    // Procedural expression & gaze state
    const preProceduralQuats = new Map<THREE.Object3D, THREE.Quaternion>();
    let hasProceduralOffsets = false;
    let pointerDown: PointerPoint | null = null;
    let isDragging = false;
    let pointerActive = false;
    const gazeTarget = { yaw: 0, pitch: 0 };
    const gazeCurrent = { yaw: 0, pitch: 0 };
    let thinkingWeight = 0;
    let typingWeight = 0;
    let nodElapsed = -1;
    const tempEuler = new THREE.Euler(0, 0, 0, "YXZ");
    const tempQuat = new THREE.Quaternion();

    const restoreProceduralBones = () => {
      if (!hasProceduralOffsets) return;
      preProceduralQuats.forEach((quat, bone) => {
        bone.quaternion.copy(quat);
      });
      hasProceduralOffsets = false;
    };

    const snapshotProceduralBones = () => {
      const list = [
        bones.head,
        bones.neck,
        bones.spine1,
        bones.spine2,
        bones.leftShoulder,
        bones.rightShoulder,
        bones.rightArm,
        bones.rightForeArm,
      ];
      for (const bone of list) {
        if (!bone) continue;
        const existing = preProceduralQuats.get(bone);
        if (existing) {
          existing.copy(bone.quaternion);
        } else {
          preProceduralQuats.set(bone, bone.quaternion.clone());
        }
      }
    };

    triggerNodRef.current = () => {
      nodElapsed = 0;
    };

    const ensureIdleActive = (fadeInSeconds = FADE_DURATION) => {
      if (!idleAction) return;
      idleAction.enabled = true;
      idleAction.setLoop(THREE.LoopRepeat, Infinity);
      idleAction.setEffectiveTimeScale(1);
      idleAction.setEffectiveWeight(1);
      if (fadeInSeconds > 0) {
        idleAction.reset().fadeIn(fadeInSeconds).play();
      } else {
        idleAction.reset().play();
      }
    };

    const playBodyClip = (clip: CicaBodyClip | null, loop: "once" | "repeat", clampWhenFinished: boolean) => {
      if (!mixer) return;
      const next = clip ? bodyActions[clip] ?? null : null;

      if (!next) {
        if (activeBodyAction) {
          fadingBodyAction = activeBodyAction;
          activeBodyAction.fadeOut(FADE_DURATION);
          activeBodyAction = null;
          ensureIdleActive(FADE_DURATION);
        } else if (idleAction && !idleAction.isRunning()) {
          ensureIdleActive(0.2);
        }
        return;
      }

      if (activeBodyAction === next && loop === "repeat" && next.isRunning()) {
        return;
      }

      const prev = activeBodyAction;
      if (fadingBodyAction === next) {
        fadingBodyAction = null;
      }
      next.reset();
      next.enabled = true;
      next.setEffectiveTimeScale(1);
      next.setEffectiveWeight(1);
      if (loop === "once") {
        next.setLoop(THREE.LoopOnce, 1);
        next.clampWhenFinished = clampWhenFinished;
      } else {
        next.setLoop(THREE.LoopRepeat, Infinity);
        next.clampWhenFinished = false;
      }

      if (prev && prev !== next) {
        fadingBodyAction = prev;
        prev.fadeOut(FADE_DURATION);
        next.fadeIn(FADE_DURATION).play();
      } else {
        if (idleAction && idleAction.isRunning()) {
          idleAction.fadeOut(0.22);
        }
        next.fadeIn(0.22).play();
      }
      activeBodyAction = next;
    };
    playBodyClipRef.current = playBodyClip;

    const triggerBlinkOnce = () => {
      if (reducedMotionRef.current || morphMeshes.length === 0) return;
      blinkElapsed = 0;
    };

    const clearBlinkTimers = () => {
      if (blinkTimer !== null) {
        window.clearTimeout(blinkTimer);
        blinkTimer = null;
      }
      if (doubleBlinkTimer !== null) {
        window.clearTimeout(doubleBlinkTimer);
        doubleBlinkTimer = null;
      }
    };

    const scheduleNextBlink = () => {
      clearBlinkTimers();
      if (cancelled || reducedMotionRef.current || morphMeshes.length === 0) return;
      blinkTimer = window.setTimeout(() => {
        if (cancelled || reducedMotionRef.current) return;
        triggerBlinkOnce();
        if (Math.random() < 0.22) {
          doubleBlinkTimer = window.setTimeout(() => {
            if (!cancelled && !reducedMotionRef.current) {
              triggerBlinkOnce();
            }
          }, 260);
        }
        scheduleNextBlink();
      }, computeNextBlinkDelayMs(Math.random()));
    };
    syncBlinkTimerRef.current = scheduleNextBlink;

    const onPointerDown = (e: PointerEvent) => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      pointerDown = { x: e.clientX, y: e.clientY };
      isDragging = true;
    };

    const onPointerUp = (e: PointerEvent) => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      const start = pointerDown;
      pointerDown = null;
      isDragging = false;
      if (start && isClickNotDrag(start, { x: e.clientX, y: e.clientY })) {
        if (!reducedMotionRef.current) {
          playBodyClip("Wave_One_Hand", "once", true);
        }
        callbacksRef.current.onUserWave?.();
      }
    };

    const onPointerMove = (e: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1;
      pointerActive = true;
      gazeTarget.yaw = THREE.MathUtils.clamp(nx * 0.28, -0.28, 0.28);
      gazeTarget.pitch = THREE.MathUtils.clamp(ny * 0.14, -0.14, 0.14);
    };

    const onPointerLeave = () => {
      pointerActive = false;
      isDragging = false;
      pointerDown = null;
      gazeTarget.yaw = 0;
      gazeTarget.pitch = 0;
    };

    const dom = renderer.domElement;
    dom.addEventListener("pointerdown", onPointerDown);
    dom.addEventListener("pointerup", onPointerUp);
    dom.addEventListener("pointermove", onPointerMove);
    dom.addEventListener("pointerleave", onPointerLeave);
    dom.addEventListener("pointercancel", onPointerLeave);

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
                std.customProgramCacheKey = () => "cica-vibrant-v1";
                std.onBeforeCompile = (shader) => {
                  shader.fragmentShader = shader.fragmentShader.replace(
                    "#include <map_fragment>",
                    `#include <map_fragment>
                    float cicaLuma = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
                    diffuseColor.rgb = clamp(mix(vec3(cicaLuma), diffuseColor.rgb, 1.24) * 1.05, 0.0, 1.0);`,
                  );
                };
                std.needsUpdate = true;
              }
            }
          }
          if (isCicaHeadBoneName(obj.name)) {
            bones.head = obj;
          } else if (obj.name === "mixamorigNeck" || obj.name === "mixamorig:Neck") {
            bones.neck = obj;
          } else if (obj.name === "mixamorigSpine1" || obj.name === "mixamorig:Spine1") {
            bones.spine1 = obj;
          } else if (obj.name === "mixamorigSpine2" || obj.name === "mixamorig:Spine2") {
            bones.spine2 = obj;
          } else if (obj.name === "mixamorigLeftShoulder" || obj.name === "mixamorig:LeftShoulder") {
            bones.leftShoulder = obj;
          } else if (obj.name === "mixamorigRightShoulder" || obj.name === "mixamorig:RightShoulder") {
            bones.rightShoulder = obj;
          } else if (obj.name === "mixamorigRightArm" || obj.name === "mixamorig:RightArm") {
            bones.rightArm = obj;
          } else if (obj.name === "mixamorigRightForeArm" || obj.name === "mixamorig:RightForeArm") {
            bones.rightForeArm = obj;
          }
        });

        modelGroup.add(root);

        // Auto-normalize height and ground feet at y = 0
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
        let waveClip: THREE.AnimationClip | null = null;
        for (const clip of gltf.animations) {
          if (clip.name === "Wave_One_Hand" || clip.name === "Walking" || clip.name === "Running") {
            bodyActions[clip.name] = mixer.clipAction(clip);
            if (clip.name === "Wave_One_Hand") waveClip = clip;
          }
        }

        // Always keep relaxed standing pose as layer-0 base so Cica never snaps back to A-pose
        if (waveClip) {
          const idleClip = createStandingIdleClip(waveClip);
          idleAction = mixer.clipAction(idleClip);
          idleAction.setLoop(THREE.LoopRepeat, Infinity);
          idleAction.setEffectiveWeight(1);
          idleAction.play();
        }

        mixer.addEventListener("finished", (event) => {
          const finishedAction = (event as unknown as { action?: THREE.AnimationAction }).action;
          if (finishedAction && finishedAction === activeBodyAction) {
            fadingBodyAction = finishedAction;
            finishedAction.fadeOut(0.4);
            activeBodyAction = null;
            ensureIdleActive(0.4);
          }
        });

        const initial = selectBodyClip(moodRef.current, reducedMotionRef.current);
        if (initial.clip) {
          playBodyClip(initial.clip, initial.loop, initial.clampWhenFinished);
        } else {
          ensureIdleActive(0);
        }
        scheduleNextBlink();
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

      // Always restore clean mixer pose before stepping mixer so procedural offsets NEVER compound across frames.
      restoreProceduralBones();

      if (mixer) {
        mixer.update(delta);
        if (fadingBodyAction && fadingBodyAction.getEffectiveWeight() <= 0.001) {
          fadingBodyAction.stop();
          fadingBodyAction = null;
        }
      }

      snapshotProceduralBones();

      const hasWeightedBodyMotion =
        activeBodyAction !== null || (fadingBodyAction !== null && fadingBodyAction.getEffectiveWeight() > 0.001);

      if (!reducedMotionRef.current) {
        hasProceduralOffsets = true;
        const currentMood = moodRef.current;
        const smooth = Math.min(1, delta * 6);

        // Smooth blend weights for procedural expressions
        const targetThinking = currentMood === "thinking" && !hasWeightedBodyMotion ? 1 : 0;
        thinkingWeight = THREE.MathUtils.lerp(thinkingWeight, targetThinking, Math.min(1, delta * 5));

        const targetTyping =
          isTypingRef.current && (currentMood === "idle" || currentMood === "greeting") && !hasWeightedBodyMotion ? 1 : 0;
        typingWeight = THREE.MathUtils.lerp(typingWeight, targetTyping, Math.min(1, delta * 5));

        let nodPitch = 0;
        let nodShoulder = 0;
        if (nodElapsed >= 0) {
          nodElapsed += delta;
          const nodDuration = 1.05;
          if (nodElapsed >= nodDuration) {
            nodElapsed = -1;
          } else {
            const p = nodElapsed / nodDuration;
            const env = Math.sin(p * Math.PI);
            nodPitch = Math.sin(p * Math.PI * 4) * 0.13 * env;
            nodShoulder = Math.abs(Math.sin(p * Math.PI * 2)) * 0.04 * env;
          }
        }

        // Natural upper-body breathing & subtle weight sway when standing
        const breathMask = hasWeightedBodyMotion ? 0 : 1;
        const breath = Math.sin(elapsed * 2.1);
        const sway = Math.sin(elapsed * 0.95);
        const calmScale = currentMood === "alert" ? 0.55 : 1;

        applyBoneEulerOffset(
          bones.spine1,
          breath * 0.015 * breathMask * calmScale,
          sway * 0.014 * breathMask * calmScale,
          (sway * 0.01 + thinkingWeight * -0.025) * breathMask * calmScale,
          tempEuler,
          tempQuat,
        );
        applyBoneEulerOffset(
          bones.spine2,
          (breath * 0.016 + thinkingWeight * 0.02) * breathMask * calmScale,
          0,
          0,
          tempEuler,
          tempQuat,
        );
        applyBoneEulerOffset(
          bones.leftShoulder,
          0,
          0,
          (breath * 0.014 + nodShoulder) * breathMask * calmScale,
          tempEuler,
          tempQuat,
        );
        applyBoneEulerOffset(
          bones.rightShoulder,
          0,
          0,
          (-breath * 0.014 - nodShoulder) * breathMask * calmScale,
          tempEuler,
          tempQuat,
        );

        // Keep right hand cleanly outside Cica's chibi cheek & leaf hat while Wave_One_Hand plays
        const waveAction = bodyActions.Wave_One_Hand;
        if (waveAction && (activeBodyAction === waveAction || fadingBodyAction === waveAction)) {
          const duration = waveAction.getClip().duration || 4.1;
          const progress = THREE.MathUtils.clamp(waveAction.time / duration, 0, 1);
          // Smooth bell curve: 0 at arm-down start/end, 1 across the raised waving middle
          const envelope = Math.min(1, Math.sin(progress * Math.PI) * 1.65);
          const clearance = envelope * waveAction.getEffectiveWeight();
          if (clearance > 0.005) {
            applyBoneEulerOffset(
              bones.rightArm,
              -0.32 * clearance,
              -0.32 * clearance,
              0,
              tempEuler,
              tempQuat,
            );
            applyBoneEulerOffset(
              bones.rightForeArm,
              -0.52 * clearance,
              0,
              0.14 * clearance,
              tempEuler,
              tempQuat,
            );
          }
        }

        // Subtle thoughtful right-arm gesture while AI is researching
        if (thinkingWeight > 0.005 && !hasWeightedBodyMotion) {
          const pondSway = Math.sin(elapsed * 2.6) * 0.03;
          applyBoneEulerOffset(
            bones.rightArm,
            -0.22 * thinkingWeight,
            0.08 * thinkingWeight,
            (-0.08 + pondSway) * thinkingWeight,
            tempEuler,
            tempQuat,
          );
          applyBoneEulerOffset(
            bones.rightForeArm,
            -0.38 * thinkingWeight,
            0,
            (-0.12 + pondSway) * thinkingWeight,
            tempEuler,
            tempQuat,
          );
        }

        // Cursor gaze + subtle autonomous look-around when idle + listening/thinking/reply nod
        const idleGlanceYaw =
          !pointerActive && !isDragging && currentMood === "idle" && !isTypingRef.current
            ? Math.sin(elapsed * 0.55) * 0.09 + Math.sin(elapsed * 0.23) * 0.05
            : 0;
        const idleGlancePitch =
          !pointerActive && !isDragging && currentMood === "idle" && !isTypingRef.current
            ? Math.sin(elapsed * 0.42) * 0.03
            : 0;
        const targetYaw = pointerActive && !isDragging ? gazeTarget.yaw : idleGlanceYaw;
        const targetPitch = pointerActive && !isDragging ? gazeTarget.pitch : idleGlancePitch;
        gazeCurrent.yaw = THREE.MathUtils.lerp(gazeCurrent.yaw, targetYaw, smooth);
        gazeCurrent.pitch = THREE.MathUtils.lerp(gazeCurrent.pitch, targetPitch, smooth);

        const thinkHeadPitch = thinkingWeight * (-0.04 + Math.sin(elapsed * 2.3) * 0.035);
        const thinkHeadYaw = thinkingWeight * -0.09;
        const thinkHeadRoll = thinkingWeight * 0.14;

        const typingHeadRoll = typingWeight * -0.09;
        const typingHeadPitch = typingWeight * 0.035;

        const totalHeadPitch = gazeCurrent.pitch + nodPitch + thinkHeadPitch + typingHeadPitch;
        const totalHeadYaw = gazeCurrent.yaw + thinkHeadYaw;
        const totalHeadRoll = thinkHeadRoll + typingHeadRoll;

        applyBoneEulerOffset(
          bones.neck,
          totalHeadPitch * 0.35,
          totalHeadYaw * 0.35,
          totalHeadRoll * 0.35,
          tempEuler,
          tempQuat,
        );
        applyBoneEulerOffset(
          bones.head,
          totalHeadPitch * 0.65,
          totalHeadYaw * 0.65,
          totalHeadRoll * 0.65,
          tempEuler,
          tempQuat,
        );
      } else {
        gazeCurrent.yaw = 0;
        gazeCurrent.pitch = 0;
        thinkingWeight = 0;
        typingWeight = 0;
        nodElapsed = -1;
      }

      // Smoothly drive Blink (procedurally, so it never zeroes out other morph targets) + all 7 expression Shape Keys
      if (morphMeshes.length > 0) {
        let blinkWeight = 0;
        if (!reducedMotionRef.current && blinkElapsed >= 0) {
          blinkElapsed += delta;
          if (blinkElapsed >= BLINK_DURATION) {
            blinkElapsed = -1;
            blinkWeight = 0;
          } else {
            blinkWeight = Math.sin((blinkElapsed / BLINK_DURATION) * Math.PI);
          }
        } else if (reducedMotionRef.current) {
          blinkElapsed = -1;
        }

        const isWaving = activeBodyAction !== null && activeBodyAction === bodyActions.Wave_One_Hand;
        const targetExp = selectFacialExpression({
          mood: moodRef.current,
          isTyping: isTypingRef.current,
          isWaving,
        });
        const expLerp = reducedMotionRef.current ? 1 : Math.min(1, delta * 7.5);
        for (const mesh of morphMeshes) {
          const dict = mesh.morphTargetDictionary;
          const inf = mesh.morphTargetInfluences;
          if (!dict || !inf) continue;
          const blinkIdx = dict.Blink;
          if (blinkIdx !== undefined) {
            inf[blinkIdx] = blinkWeight;
          }
          for (const key of CICA_EXPRESSION_KEYS) {
            const idx = dict[key];
            if (idx === undefined) continue;
            let goal = targetExp[key];
            if (key === "EyeSmile" || key === "EyeWide") {
              // Soften EyeSmile/EyeWide while Blink is closing eyelids so lids never clip
              goal *= Math.max(0, 1 - blinkWeight * 0.85);
            }
            inf[idx] = THREE.MathUtils.lerp(inf[idx] ?? 0, goal, expLerp);
          }
        }
      }

      controls.update();
      renderer.render(scene, camera);
    };
    rafId = window.requestAnimationFrame(animate);

    return () => {
      cancelled = true;
      playBodyClipRef.current = null;
      triggerNodRef.current = null;
      syncBlinkTimerRef.current = null;
      clearBlinkTimers();
      window.cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      themeObserver.disconnect();
      dom.removeEventListener("pointerdown", onPointerDown);
      dom.removeEventListener("pointerup", onPointerUp);
      dom.removeEventListener("pointermove", onPointerMove);
      dom.removeEventListener("pointerleave", onPointerLeave);
      dom.removeEventListener("pointercancel", onPointerLeave);
      controls.dispose();
      mixer?.stopAllAction();
      disposeObject3D(scene);
      renderer.dispose();
      if (dom.parentNode === container) {
        container.removeChild(dom);
      }
    };
  }, []);

  return <div ref={containerRef} className="h-full w-full cursor-grab active:cursor-grabbing" />;
}
