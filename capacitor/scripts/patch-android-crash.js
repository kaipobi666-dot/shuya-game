#!/usr/bin/env node
/* Workflow entry point: android-build2 calls patch-android-crash.js android.
   The real implementation is patch-android-crashfix.js (ignores args). */
require('./patch-android-crashfix.js');
