#!/usr/bin/env node
/**
 * extract_xnb.mjs - Extract PNG images from Stardew Valley .xnb files
 *
 * Uses the pure-JS `xnb` npm package (xnb-js by Lybell) which handles
 * LZX-compressed XNB files without any native dependencies.
 *
 * Usage:
 *   node extract_xnb.mjs <input.xnb> [output.png]
 *   node extract_xnb.mjs <input_dir> <output_dir>
 *
 * Examples:
 *   # Single file
 *   node extract_xnb.mjs Portraits/Abigail.xnb Abigail.png
 *
 *   # Entire directory (recursively)
 *   node extract_xnb.mjs "/path/to/Stardew Valley/Content" ./extracted
 */

import { readFile, writeFile, mkdir, readdir, stat } from "node:fs/promises";
import { join, basename, extname, relative, dirname } from "node:path";
import { unpackToFiles, unpackToContent } from "xnb";

async function extractSingleFile(inputPath, outputPath) {
  const buffer = await readFile(inputPath);
  const files = await unpackToFiles(buffer, {
    contentOnly: true,
    fileName: basename(inputPath, ".xnb"),
  });

  let extracted = 0;
  for (const { data, extension } of files) {
    const outFile =
      outputPath ||
      inputPath.replace(/\.xnb$/i, "") + "." + extension;
    await mkdir(dirname(outFile), { recursive: true });
    // xnb-js may return Blob (browser-like) or Uint8Array; handle both
    let buf;
    if (data instanceof Blob) {
      buf = Buffer.from(await data.arrayBuffer());
    } else if (data instanceof Uint8Array) {
      buf = data;
    } else if (typeof data === "string") {
      buf = data;
    } else {
      buf = Buffer.from(data);
    }
    await writeFile(outFile, buf);
    const size = typeof buf === "string" ? buf.length : buf.byteLength;
    console.log(`  -> ${outFile} (${size} bytes, .${extension})`);
    extracted++;
  }
  return extracted;
}

async function extractDirectory(inputDir, outputDir) {
  const entries = await readdir(inputDir, { withFileTypes: true });
  let total = 0;
  let errors = 0;

  for (const entry of entries) {
    const fullPath = join(inputDir, entry.name);

    if (entry.isDirectory()) {
      const subOut = join(outputDir, entry.name);
      const result = await extractDirectory(fullPath, subOut);
      total += result.total;
      errors += result.errors;
    } else if (entry.name.endsWith(".xnb")) {
      const relName = basename(entry.name, ".xnb");
      try {
        const buffer = await readFile(fullPath);
        const files = await unpackToFiles(buffer, {
          contentOnly: true,
          fileName: relName,
        });

        for (const { data, extension } of files) {
          const outFile = join(outputDir, relName + "." + extension);
          await mkdir(outputDir, { recursive: true });
          let buf;
          if (data instanceof Blob) {
            buf = Buffer.from(await data.arrayBuffer());
          } else if (data instanceof Uint8Array) {
            buf = data;
          } else if (typeof data === "string") {
            buf = data;
          } else {
            buf = Buffer.from(data);
          }
          await writeFile(outFile, buf);
          total++;
        }
        if (total % 50 === 0 && total > 0) {
          console.log(`  ... ${total} files extracted so far`);
        }
      } catch (err) {
        console.error(`  ERROR: ${fullPath}: ${err.message}`);
        errors++;
      }
    }
  }
  return { total, errors };
}

async function main() {
  const args = process.argv.slice(2);

  if (args.length === 0) {
    console.log("Usage:");
    console.log("  node extract_xnb.mjs <input.xnb> [output.png]");
    console.log("  node extract_xnb.mjs <input_dir> <output_dir>");
    process.exit(1);
  }

  const input = args[0];
  const output = args[1];
  const inputStat = await stat(input);

  if (inputStat.isFile()) {
    console.log(`Extracting: ${input}`);
    const count = await extractSingleFile(input, output);
    console.log(`Done. Extracted ${count} file(s).`);
  } else if (inputStat.isDirectory()) {
    if (!output) {
      console.error("Error: output directory required when input is a directory");
      process.exit(1);
    }
    console.log(`Extracting directory: ${input}`);
    console.log(`Output: ${output}`);
    const { total, errors } = await extractDirectory(input, output);
    console.log(`\nDone. Extracted ${total} files, ${errors} errors.`);
  }
}

main().catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
