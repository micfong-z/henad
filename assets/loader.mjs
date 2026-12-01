// Loader of the web build. It shows the download of the wasm module in the loading bar of `index.html`.
//
// Trunk imports this module through the `data-initializer` attribute in `index.html`, and calls its hooks while it
// fetches the wasm module. `current` counts the bytes received, after the browser has removed any compression.
// `total` is the size of the wasm file, which `scripts/web_wasm_size.sh` writes into the page once wasm-opt has run.
//
// The percentage covers the download only. Once the bytes are in, the full bar reads Starting and pulses until
// henad-app's `start_web` removes the `loading_text` element. A failure to start replaces that element's text.

// Bytes in a megabyte, counted in powers of 1024 as henad-core's `fmt_bytes` counts them.
const MEGABYTE = 1024 * 1024;

// Returns `bytes` in megabytes, to one decimal place.
function megabytes(bytes) {
  return (bytes / MEGABYTE).toFixed(1);
}

// Returns the hooks Trunk calls while it loads the wasm module. A page without the loading bar gets no hooks.
export default function loader() {
  const bar = document.getElementById('loading_bar');
  const fill = document.getElementById('loading_fill');
  const label = document.getElementById('loading_label');
  const detail = document.getElementById('loading_detail');
  if (!bar || !fill || !label || !detail) {
    return {};
  }

  return {
    onProgress: ({ current, total }) => {
      if (current >= total) {
        bar.classList.add('starting');
        fill.style.width = '100%';
        label.textContent = 'Starting';
        detail.textContent = '';
        return;
      }
      const percent = Math.floor((100 * current) / total);
      fill.style.width = `${percent}%`;
      label.textContent = `Loading ${percent}%`;
      detail.textContent = `${megabytes(current)} of ${megabytes(total)} MB`;
    },
    // Trunk passes the error here and does not throw it, and without this hook a failed load leaves the bar as it is.
    // The note on cross-origin isolation, when the page shows one, stays below the message.
    onFailure: (error) => {
      console.error('the app failed to load:', error);
      const message = document.createElement('p');
      const reason = error instanceof Error ? error.message : String(error);
      message.textContent = `The app failed to load: ${reason}`;
      bar.replaceWith(message);
      detail.remove();
    },
  };
}
