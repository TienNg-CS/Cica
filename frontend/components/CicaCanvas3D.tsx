"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

import {
  CICA_BLINK_CLIP,
  computeNextBlinkDelayMs,
  isCicaHeadBoneName,
  isClickNotDrag,
  selectBodyClip,
  type CicaBodyClip,
  type CicaMood,
  type PointerPoint,
} from "@/lib/cicaState";

export interface CicaCanvas3DProps {
  mood: CicaMood;
  waveNonce: number;
  reducedMotion: boolean;
  onReady?: () => void;
  onError?: (reason: string) => void;
  onUserWave?: () => void;
}

const MODEL_URL = "/models/cica.glb";
const TARGET_HEIGHT = 1.32;
const FADE_DURATION = 0.25;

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
    // Fallback: compute bounds from bone world positions + raw geometry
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

export default function CicaCanvas3D({
  mood,
  waveNonce,
  reducedMotion,
  onReady,
  onError,
  onUserWave,
}: CicaCanvas3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const moodRef = useRef<CicaMood>(mood);
  const reducedMotionRef = useRef<boolean>(reducedMotion);
  const callbacksRef = useRef({ onReady, onError, onUserWave });
  callbacksRef.current = { onReady, onError, onUserWave };

  const playBodyClipRef = useRef<
    ((clip: CicaBodyClip | null, loop: "once" | "repeat", clampWhenFinished: boolean) => void) | null
  >(null);
  const lastWaveNonceRef = useRef<number>(waveNonce);

  useEffect(() => {
    moodRef.current = mood;
    const { clip, loop, clampWhenFinished } = selectBodyClip(mood, reducedMotionRef.current);
    playBodyClipRef.current?.(clip, loop, clampWhenFinished);
  }, [mood]);

  useEffect(() => {
    reducedMotionRef.current = reducedMotion;
    const { clip, loop, clampWhenFinished } = selectBodyClip(moodRef.current, reducedMotion);
    playBodyClipRef.current?.(clip, loop, clampWhenFinished);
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
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    renderer.domElement.style.display = "block";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();

    const width = Math.max(container.clientWidth, 1);
    const height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);

    const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 20);
    camera.position.set(0, 0.78, 2.55);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableZoom = false;
    controls.enablePan = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minPolarAngle = Math.PI * 0.34;
    controls.maxPolarAngle = Math.PI * 0.56;
    controls.target.set(0, 0.66, 0);
    controls.update();
    // OrbitControls sets touchAction="none" in its constructor; re-allow vertical page scroll on touch devices.
    renderer.domElement.style.touchAction = "pan-y";

    // 3-point studio lighting + soft hemisphere fill
    const hemiLight = new THREE.HemisphereLight(0xf5fffb, 0xc3dad2, 1.35);
    scene.add(hemiLight);

    const keyLight = new THREE.DirectionalLight(0xfffaf2, 1.5);
    keyLight.position.set(1.8, 2.8, 2.4);
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xd8f3ea, 0.65);
    fillLight.position.set(-2.0, 1.4, 1.6);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x5fc2a6, 0.85);
    rimLight.position.set(-0.8, 2.0, -2.2);
    scene.add(rimLight);

    const applyThemeLighting = () => {
      if (isDarkTheme()) {
        hemiLight.color.setHex(0xdaf4eb);
        hemiLight.groundColor.setHex(0x132627);
        hemiLight.intensity = 1.15;
        keyLight.intensity = 1.65;
        fillLight.intensity = 0.55;
        rimLight.intensity = 1.15;
      } else {
        hemiLight.color.setHex(0xf5fffb);
        hemiLight.groundColor.setHex(0xc3dad2);
        hemiLight.intensity = 1.35;
        keyLight.intensity = 1.5;
        fillLight.intensity = 0.65;
        rimLight.intensity = 0.85;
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
    let blinkAction: THREE.AnimationAction | null = null;
    let activeBodyAction: THREE.AnimationAction | null = null;
    let fadingBodyAction: THREE.AnimationAction | null = null;
    let headBone: THREE.Object3D | null = null;
    let headRestQuat: THREE.Quaternion | null = null;
    let blinkTimer: number | null = null;

    // Gaze tracking state
    let pointerDown: PointerPoint | null = null;
    let isDragging = false;
    let pointerActive = false;
    const gazeTarget = { yaw: 0, pitch: 0 };
    const gazeCurrent = { yaw: 0, pitch: 0 };
    const headOffsetQuat = new THREE.Quaternion();
    const headEuler = new THREE.Euler(0, 0, 0, "YXZ");

    const playBodyClip = (clip: CicaBodyClip | null, loop: "once" | "repeat", clampWhenFinished: boolean) => {
      if (!mixer) return;
      const next = clip ? bodyActions[clip] ?? null : null;

      if (!next) {
        if (activeBodyAction) {
          fadingBodyAction = activeBodyAction;
          activeBodyAction.fadeOut(FADE_DURATION);
          activeBodyAction = null;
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
        next.fadeIn(0.18).play();
      }
      activeBodyAction = next;
    };
    playBodyClipRef.current = playBodyClip;

    const scheduleNextBlink = () => {
      if (cancelled) return;
      if (blinkTimer !== null) {
        window.clearTimeout(blinkTimer);
        blinkTimer = null;
      }
      blinkTimer = window.setTimeout(() => {
        if (cancelled) return;
        if (blinkAction && !reducedMotionRef.current) {
          blinkAction.reset();
          blinkAction.setLoop(THREE.LoopOnce, 1);
          blinkAction.clampWhenFinished = false;
          blinkAction.play();
        }
        scheduleNextBlink();
      }, computeNextBlinkDelayMs(Math.random()));
    };

    const onPointerDown = (e: PointerEvent) => {
      pointerDown = { x: e.clientX, y: e.clientY };
      isDragging = true;
    };

    const onPointerUp = (e: PointerEvent) => {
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
      gazeTarget.yaw = THREE.MathUtils.clamp(nx * 0.24, -0.24, 0.24);
      gazeTarget.pitch = THREE.MathUtils.clamp(ny * 0.12, -0.12, 0.12);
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
            obj.frustumCulled = false;
          }
          if (isCicaHeadBoneName(obj.name)) {
            headBone = obj;
            headRestQuat = obj.quaternion.clone();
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
        for (const clip of gltf.animations) {
          if (clip.name === CICA_BLINK_CLIP) {
            blinkAction = mixer.clipAction(clip);
          } else if (clip.name === "Wave_One_Hand" || clip.name === "Walking" || clip.name === "Running") {
            bodyActions[clip.name] = mixer.clipAction(clip);
          }
        }

        mixer.addEventListener("finished", (event) => {
          const finishedAction = (event as unknown as { action?: THREE.AnimationAction }).action;
          if (finishedAction && finishedAction === activeBodyAction) {
            fadingBodyAction = finishedAction;
            finishedAction.fadeOut(0.35);
            activeBodyAction = null;
          }
        });

        // Play initial mood action and start independent blink schedule
        const initial = selectBodyClip(moodRef.current, reducedMotionRef.current);
        playBodyClip(initial.clip, initial.loop, initial.clampWhenFinished);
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

      if (mixer) {
        mixer.update(delta);
        if (fadingBodyAction && fadingBodyAction.getEffectiveWeight() <= 0.001) {
          fadingBodyAction.stop();
          fadingBodyAction = null;
        }
      }

      const hasWeightedBodyMotion =
        activeBodyAction !== null || (fadingBodyAction !== null && fadingBodyAction.getEffectiveWeight() > 0.001);

      // Subtle idle breathing float when standing still
      if (!reducedMotionRef.current && !hasWeightedBodyMotion) {
        modelGroup.position.y = Math.sin(elapsed * 2.1) * 0.007;
      } else {
        modelGroup.position.y = THREE.MathUtils.lerp(modelGroup.position.y, 0, Math.min(1, delta * 8));
      }

      // Subtle head gaze tracking layered cleanly over current pose without compounding across frames
      if (headBone && headRestQuat) {
        if (!hasWeightedBodyMotion) {
          headBone.quaternion.copy(headRestQuat);
        }
        if (!reducedMotionRef.current) {
          const targetYaw = pointerActive && !isDragging ? gazeTarget.yaw : 0;
          const targetPitch = pointerActive && !isDragging ? gazeTarget.pitch : 0;
          const smooth = Math.min(1, delta * 6);
          gazeCurrent.yaw = THREE.MathUtils.lerp(gazeCurrent.yaw, targetYaw, smooth);
          gazeCurrent.pitch = THREE.MathUtils.lerp(gazeCurrent.pitch, targetPitch, smooth);
          if (Math.abs(gazeCurrent.yaw) > 0.0005 || Math.abs(gazeCurrent.pitch) > 0.0005) {
            headEuler.set(gazeCurrent.pitch, gazeCurrent.yaw, 0);
            headOffsetQuat.setFromEuler(headEuler);
            headBone.quaternion.multiply(headOffsetQuat);
          }
        } else {
          gazeCurrent.yaw = 0;
          gazeCurrent.pitch = 0;
        }
      }

      controls.update();
      renderer.render(scene, camera);
    };
    rafId = window.requestAnimationFrame(animate);

    return () => {
      cancelled = true;
      playBodyClipRef.current = null;
      if (blinkTimer !== null) {
        window.clearTimeout(blinkTimer);
      }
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
