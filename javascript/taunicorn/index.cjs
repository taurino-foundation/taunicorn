const { arch, env, platform, report } = require('node:process')

function loadBinding() {
  if (env.NAPI_RS_FORCE_WASI === 'error' || env.NAPI_RS_WASI_FLAVOR) {
    throw new Error('WASI binding not found: Taunicorn bundles native bindings only.')
  }
  if (env.NAPI_RS_NATIVE_LIBRARY_PATH) {
    return require(env.NAPI_RS_NATIVE_LIBRARY_PATH)
  }

  let abi
  if (platform === 'linux' && arch === 'x64' && report.getReport().header.glibcVersionRuntime) {
    abi = 'linux-x64-gnu'
  } else if (platform === 'win32' && arch === 'x64') {
    abi = 'win32-x64-msvc'
  } else if (platform === 'darwin' && (arch === 'x64' || arch === 'arm64')) {
    abi = `darwin-${arch}`
  } else {
    const error = new Error(
      `Taunicorn does not support ${platform}/${arch}. Bundled targets: Linux x64 (glibc), Windows x64, macOS x64 and arm64.`,
    )
    error.code = 'ERR_TAUNICORN_UNSUPPORTED_PLATFORM'
    throw error
  }

  try {
    return require(`./taunicorn.${abi}.node`)
  } catch (cause) {
    const error = new Error(`Taunicorn could not load its bundled binding for ${abi}.`, { cause })
    error.code = 'ERR_TAUNICORN_BINDING_LOAD'
    throw error
  }
}

const binding = loadBinding()
if (!Object.hasOwn(binding, '__napiBindingTarget') && Object.isExtensible(binding)) {
  Object.defineProperty(binding, '__napiBindingTarget', {
    configurable: true,
    enumerable: true,
    value: 'native',
    writable: true,
  })
}

exports.__napiBindingTarget = binding.__napiBindingTarget
module.exports = binding
module.exports.Client = binding.Client
module.exports.Connection = binding.Connection
module.exports.ReadHalf = binding.ReadHalf
module.exports.SecureConnection = binding.SecureConnection
module.exports.Server = binding.Server
module.exports.WriteHalf = binding.WriteHalf
module.exports.connectTransport = binding.connectTransport
module.exports.generateIdentityPrivateKey = binding.generateIdentityPrivateKey
module.exports.identityPublicKey = binding.identityPublicKey
module.exports.startTransport = binding.startTransport
