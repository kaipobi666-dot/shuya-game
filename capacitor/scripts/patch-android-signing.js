#!/usr/bin/env node
/* Workflow entry point: android-build2 calls patch-android-signing.js android
   and injects ANDROID_KEYSTORE_PASSWORD / ANDROID_KEY_ALIAS /
   ANDROID_KEY_PASSWORD at bundleRelease time, with the keystore decoded to
   android/app/upload-keystore.jks.
   The real implementation patch-android-release-signing.js inserts a Gradle
   signing block reading KEYSTORE_FILE / KEYSTORE_PASSWORD / KEY_ALIAS /
   KEY_PASSWORD. Map the names here, run it, then rewrite the inserted
   getenv names in build.gradle to the workflow's ANDROID_* names so Gradle
   actually sees the secrets. No secret values are written to disk. */
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const projectDir = path.resolve(__dirname, '..');
const gradlePath = path.join(projectDir, 'android', 'app', 'build.gradle');

const env = Object.assign({}, process.env, {
  KEYSTORE_FILE: 'upload-keystore.jks',
  KEYSTORE_PASSWORD: process.env.ANDROID_KEYSTORE_PASSWORD || process.env.KEYSTORE_PASSWORD || '',
  KEY_ALIAS: process.env.ANDROID_KEY_ALIAS || process.env.KEY_ALIAS || '',
  KEY_PASSWORD: process.env.ANDROID_KEY_PASSWORD || process.env.KEY_PASSWORD || '',
});

execFileSync(process.execPath,
  [path.join(__dirname, 'patch-android-release-signing.js'), gradlePath],
  { stdio: 'inherit', env });

let g = fs.readFileSync(gradlePath, 'utf8');
g = g
  .replace(/System\.getenv\('KEYSTORE_FILE'\) \?: 'shuya-release\.keystore'/,
           "System.getenv('KEYSTORE_FILE') ?: 'upload-keystore.jks'")
  .replace(/System\.getenv\('KEYSTORE_PASSWORD'\)/g,
           "System.getenv('ANDROID_KEYSTORE_PASSWORD')")
  .replace(/System\.getenv\('KEY_ALIAS'\)/g,
           "System.getenv('ANDROID_KEY_ALIAS')")
  .replace(/System\.getenv\('KEY_PASSWORD'\)/g,
           "System.getenv('ANDROID_KEY_PASSWORD')");
fs.writeFileSync(gradlePath, g, 'utf8');
console.log('[patch-signing] Gradle signing env mapped to ANDROID_* workflow secrets, keystore upload-keystore.jks.');
