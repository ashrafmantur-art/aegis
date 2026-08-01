"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";

/**
 * The landing page's signature visual: a geodesic (icosahedral) shield
 * core built from wireframe facets, wrapped in a slow-rotating ring of
 * hex nodes, drifting in a field of particles. Ties the visual language
 * back to the product's shield mark instead of a generic rotating-sphere
 * hero.
 *
 * Pure three.js (no @react-three/fiber) -- a single scene set up once in
 * an effect and torn down on unmount. Respects prefers-reduced-motion by
 * freezing rotation but still rendering a static frame.
 */
export function ThreatCore3D({ className }: { className?: string }) {
  const mountRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const width = mount.clientWidth;
    const height = mount.clientHeight;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100);
    camera.position.set(0, 0, 7.5);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mount.appendChild(renderer.domElement);

    // --- Core: layered geodesic wireframe shells ---------------------------
    const core = new THREE.Group();
    const coreColors = [0x3e7bfa, 0x9b5cff, 0x33e6c9];
    [2.1, 2.55, 3.0].forEach((r, i) => {
      const geo = new THREE.IcosahedronGeometry(r, 1);
      const wire = new THREE.WireframeGeometry(geo);
      const mat = new THREE.LineBasicMaterial({
        color: coreColors[i % coreColors.length],
        transparent: true,
        opacity: 0.35 - i * 0.07,
      });
      const shell = new THREE.LineSegments(wire, mat);
      core.add(shell);
    });

    // --- Ring of hex nodes ("shield plates") --------------------------------
    const ringGroup = new THREE.Group();
    const nodeGeo = new THREE.CircleGeometry(0.07, 6); // hexagon
    const nodeCount = 18;
    for (let i = 0; i < nodeCount; i++) {
      const angle = (i / nodeCount) * Math.PI * 2;
      const nodeMat = new THREE.MeshBasicMaterial({
        color: i % 3 === 0 ? 0x9b5cff : 0x3e7bfa,
        transparent: true,
        opacity: 0.85,
      });
      const node = new THREE.Mesh(nodeGeo, nodeMat);
      node.position.set(Math.cos(angle) * 3.8, Math.sin(angle) * 3.8, 0);
      ringGroup.add(node);
    }

    // --- Ambient particle field ---------------------------------------------
    const particleCount = 260;
    const positions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      positions[i * 3] = (Math.random() - 0.5) * 16;
      positions[i * 3 + 1] = (Math.random() - 0.5) * 16;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 10 - 2;
    }
    const particleGeo = new THREE.BufferGeometry();
    particleGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const particleMat = new THREE.PointsMaterial({
      color: 0x6fa0ff,
      size: 0.035,
      transparent: true,
      opacity: 0.55,
    });
    const particles = new THREE.Points(particleGeo, particleMat);

    scene.add(core);
    scene.add(ringGroup);
    scene.add(particles);

    let frameId: number;
    let t = 0;
    const animate = () => {
      if (!prefersReducedMotion) {
        t += 0.0035;
        core.rotation.y = t;
        core.rotation.x = Math.sin(t * 0.6) * 0.15;
        ringGroup.rotation.z = -t * 0.7;
        particles.rotation.y = t * 0.15;
      }
      renderer.render(scene, camera);
      frameId = requestAnimationFrame(animate);
    };
    animate();

    const handleResize = () => {
      if (!mount) return;
      const w = mount.clientWidth;
      const h = mount.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", handleResize);

    return () => {
      cancelAnimationFrame(frameId);
      window.removeEventListener("resize", handleResize);
      renderer.dispose();
      particleGeo.dispose();
      particleMat.dispose();
      nodeGeo.dispose();
      core.children.forEach((c) => {
        if (c instanceof THREE.LineSegments) {
          c.geometry.dispose();
          (c.material as THREE.Material).dispose();
        }
      });
      if (mount.contains(renderer.domElement)) mount.removeChild(renderer.domElement);
    };
  }, []);

  return <div ref={mountRef} className={className} aria-hidden="true" />;
}
