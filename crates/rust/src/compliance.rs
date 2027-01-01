// SPDX-License-Identifier: MIT OR Apache-2.0
//! OS-backed peer verification is mandatory for every connection.
//! Unix requires an existing absolute, owner-only `XDG_RUNTIME_DIR`. No fallback, automatic
//! overwrite or unlink (even on stop): choose a fresh name or clean the directory offline.
//! Windows consumes one bounded opening byte before admitting the client token. Account
//! authentication is not authentication of a particular executable or login session.
//!
//! Unix: use a real 0700 directory below root-/effective-user-owned, non-group/world-writable
//! ancestors. Linux needs `/proc/self/fd`; Linux requests mode 0600. macOS/FreeBSD
//! require an owner-only socket at creation (e.g. service umask 0077). macOS rejects extended
//! directory ACLs and cannot supply a PID through this backend. FreeBSD rejects NFSv4 ACL
//! filesystems and missing PID when required. Other Unix ACL models fail closed.
//! Windows: local pipe only, exact owner-only duplex/instance DACL checked on the client
//! handle. Server queries the opening record's impersonation token and reverts synchronously;
//! an already-impersonating accept thread is unsupported. No PID-to-token lookup or cross-user
//! grants. OS refusals before admission remain OS errors, not inferred attack diagnoses.
//! Defaults: 64 pending identity checks, five seconds per check, 256 live ends, 64 per account.
use {
  crate::{RawListener, RawStream},
  anyhow::Result,
  std::{
    collections::HashMap,
    fmt,
    sync::{Arc, LazyLock, Mutex},
    time::Duration,
  },
  tokio::sync::Semaphore,
};
#[cfg(unix)]
#[path = "compliance/unix.rs"]
mod os;
#[cfg(windows)]
#[path = "compliance/windows.rs"]
mod os;
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
#[non_exhaustive]
pub enum AdmissionError {
  InvalidEndpoint,
  UnauthorizedIpcPeer,
  MissingPeerIdentity,
  InsecureSocketPermissions,
  StreamQuotaExceeded,
  AdmissionTimeout,
  #[cfg(not(target_os = "linux"))]
  UnsupportedPlatform,
}
impl fmt::Display for AdmissionError {
  fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
    write!(f, "{self:?}")
  }
}
impl std::error::Error for AdmissionError {}
#[derive(Clone, Hash, Eq, PartialEq)]
#[allow(dead_code)] // Native account types differ across targets.
enum Principal {
  Uid(u32),
  Sid(String),
}
struct Identity {
  user: Principal,
  gid: Option<u32>,
  pid: Option<u32>,
}

/// Lists are conjunctive restrictions on the same-user boundary. `None` skips that filter;
/// an empty list admits nobody. SIDs use canonical numeric notation. PIDs are OS snapshots,
/// never used to look up an account. Counts include inbound and outbound connections across
/// private endpoints in this core instance; each live stream owns one lease.
#[derive(Clone, Debug)]
pub struct IpcCompliancePolicyEngine {
  pub allowed_uids: Option<Vec<u32>>,
  pub allowed_gids: Option<Vec<u32>>,
  pub allowed_pids: Option<Vec<u32>>,
  pub allowed_sids: Option<Vec<String>>,
  pub max_connections: usize,
  pub max_per_user: usize,
}
impl Default for IpcCompliancePolicyEngine {
  fn default() -> Self {
    Self {
      allowed_uids: None,
      allowed_gids: None,
      allowed_pids: None,
      allowed_sids: None,
      max_connections: 256,
      max_per_user: 64,
    }
  }
}
fn require<T: PartialEq>(list: &Option<Vec<T>>, value: Option<&T>) -> Result<(), AdmissionError> {
  if let Some(list) = list {
    if !list.contains(value.ok_or(AdmissionError::MissingPeerIdentity)?) {
      return Err(AdmissionError::UnauthorizedIpcPeer);
    }
  }
  Ok(())
}
impl IpcCompliancePolicyEngine {
  fn check(&self, local: &Principal, peer: &Identity) -> Result<(), AdmissionError> {
    if local != &peer.user {
      return Err(AdmissionError::UnauthorizedIpcPeer);
    }
    let (uid, sid) = match &peer.user {
      Principal::Uid(u) => (Some(u), None),
      Principal::Sid(s) => (None, Some(s)),
    };
    require(&self.allowed_uids, uid)?;
    require(&self.allowed_sids, sid)?;
    require(&self.allowed_gids, peer.gid.as_ref())?;
    require(&self.allowed_pids, peer.pid.as_ref())
  }
  fn admit(&self, peer: Identity) -> Result<Lease> {
    self.check(&os::local_user()?, &peer)?;
    Ok(Lease::reserve(&COUNTS, peer.user, self.max_connections, self.max_per_user)?)
  }
}
#[derive(Default)]
struct Counts {
  total: usize,
  users: HashMap<Principal, usize>,
}
static COUNTS: LazyLock<Arc<Mutex<Counts>>> = LazyLock::new(Default::default);
static PENDING: Semaphore = Semaphore::const_new(64);

#[cfg(test)]
#[test]
fn peer_must_match_local_account_even_if_allowlisted() {
  let peer = Identity { user: Principal::Uid(5), gid: None, pid: None };
  let mut policy =
    IpcCompliancePolicyEngine { allowed_uids: Some(vec![5]), ..Default::default() };
  assert_eq!(policy.check(&peer.user, &peer), Ok(()));
  assert_eq!(policy.check(&Principal::Uid(6), &peer), Err(AdmissionError::UnauthorizedIpcPeer));
  policy.allowed_pids = Some(vec![8]);
  assert_eq!(policy.check(&peer.user, &peer), Err(AdmissionError::MissingPeerIdentity));
}

#[cfg(test)]
#[test]
fn quota_limits_users_and_total_until_drop() {
  let counts = Arc::new(Mutex::new(Counts::default()));
  let reserve = |uid| Lease::reserve(&counts, Principal::Uid(uid), 2, 1);
  let first = reserve(1).unwrap();
  assert!(matches!(reserve(1), Err(AdmissionError::StreamQuotaExceeded)));
  let other = reserve(2).unwrap();
  assert!(matches!(reserve(3), Err(AdmissionError::StreamQuotaExceeded)));
  drop(first);
  drop(reserve(1).unwrap());
  drop(other);
  assert!(counts.lock().unwrap().users.is_empty());
}

async fn blocking_admission<T: Send + 'static>(
  slots: &'static Semaphore,
  job: impl FnOnce() -> Result<T> + Send + 'static,
) -> Result<(T, tokio::sync::SemaphorePermit<'static>)> {
  let slot = slots.try_acquire().map_err(|_| AdmissionError::StreamQuotaExceeded)?;
  // Cancelling the waiter cannot stop an OS call. Return its slot with the result.
  tokio::task::spawn_blocking(move || job().map(|value| (value, slot))).await?
}

#[cfg(test)]
#[tokio::test]
async fn cancelled_admission_retains_slot_until_worker_exits() {
  static SLOTS: Semaphore = Semaphore::const_new(1);
  let (started, ready) = tokio::sync::oneshot::channel();
  let (release, wait) = std::sync::mpsc::channel();
  let task = tokio::spawn(blocking_admission(&SLOTS, move || {
    started.send(()).unwrap();
    wait.recv_timeout(Duration::from_secs(5))?;
    Ok(())
  }));
  tokio::time::timeout(Duration::from_secs(2), ready).await.unwrap().unwrap();
  task.abort();
  assert!(task.await.unwrap_err().is_cancelled());
  let occupied = SLOTS.try_acquire().is_err();
  release.send(()).unwrap();
  assert!(occupied, "an abandoned worker still owns its slot");
  let _restored =
    tokio::time::timeout(Duration::from_secs(2), SLOTS.acquire()).await.unwrap().unwrap();
}
pub(crate) struct Lease {
  counts: Arc<Mutex<Counts>>,
  user: Principal,
}
impl Lease {
  fn reserve(
    counts: &Arc<Mutex<Counts>>,
    user: Principal,
    total: usize,
    per_user: usize,
  ) -> Result<Self, AdmissionError> {
    let mut c = counts.lock().map_err(|_| AdmissionError::StreamQuotaExceeded)?;
    if c.total >= total || c.users.get(&user).copied().unwrap_or(0) >= per_user {
      return Err(AdmissionError::StreamQuotaExceeded);
    }
    *c.users.entry(user.clone()).or_default() += 1;
    c.total += 1;
    Ok(Self { counts: counts.clone(), user })
  }
}
impl Drop for Lease {
  fn drop(&mut self) {
    let mut c = self.counts.lock().unwrap_or_else(|e| e.into_inner());
    c.total -= 1;
    let n = c.users.get_mut(&self.user).expect("live admission lease");
    *n -= 1;
    if *n == 0 {
      c.users.remove(&self.user);
    }
  }
}
pub(super) fn validate(name: &str) -> Result<()> {
  if name.is_empty()
    || name.len() > 64
    || !name.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.'))
    || name.starts_with('.')
  {
    return Err(AdmissionError::InvalidEndpoint.into());
  }
  Ok(())
}
pub(super) async fn listen(name: &str) -> Result<RawListener> {
  let name = name.to_owned();
  let (listener, _slot) = blocking_admission(&PENDING, move || os::listen(&name)).await?;
  Ok(listener)
}
pub(super) async fn connect(
  name: &str,
  policy: &IpcCompliancePolicyEngine,
) -> Result<(RawStream, Lease)> {
  validate(name)?;
  tokio::time::timeout(Duration::from_secs(5), os::connect(name, policy))
    .await
    .map_err(|_| AdmissionError::AdmissionTimeout)?
}
pub(super) async fn accept(
  stream: &RawStream,
  policy: &IpcCompliancePolicyEngine,
) -> Result<Lease> {
  let _slot = PENDING.try_acquire().map_err(|_| AdmissionError::StreamQuotaExceeded)?;
  let peer = tokio::time::timeout(Duration::from_secs(5), os::peer(stream))
    .await
    .map_err(|_| AdmissionError::AdmissionTimeout)??;
  policy.admit(peer)
}
