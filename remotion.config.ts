import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
// WebGL in headless Chrome: "angle" fails on this machine, "swangle" (software
// ANGLE) and "vulkan" work. swangle is slowest but most reliable.
Config.setChromiumOpenGlRenderer("swangle");
Config.setConcurrency(1); // Three.js scenes are heavy; raise if renders are stable.
