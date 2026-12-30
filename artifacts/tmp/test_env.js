process.env.VITE_API_URL = "http://localhost:8010/api/v1";
const { loadEnv } = require("D:/MIZANIFY/frontend/node_modules/vite/dist/node/index.js");
const env = loadEnv("development", "D:/MIZANIFY/frontend", "VITE_");
console.log("RESOLVED VITE_API_URL =", env.VITE_API_URL);
