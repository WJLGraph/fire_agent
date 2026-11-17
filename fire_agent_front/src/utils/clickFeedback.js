/**
 * 全局点击涟漪：任何按钮按下时在指针位置扩散一圈 currentColor 涟漪，
 * 与 click-feedback.css 的压暗/缩放共同构成「每次点击都有回馈」。
 * 动效闸门关闭时不注入（压暗反馈仍在）；键盘合成点击（click.detail===0）居中扩散。
 */
const SELECTOR = 'button, [role="button"], .el-input-number__increase, .el-input-number__decrease'

function motionAllowed() {
  const root = document.documentElement
  if (root.dataset.motionAllowed === 'false') return false
  if (root.dataset.motion === 'on') return true
  return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function usable(host) {
  return !!host && !host.disabled && host.getAttribute('aria-disabled') !== 'true'
}

function spawn(host, x, y) {
  const rect = host.getBoundingClientRect()
  if (!rect.width || !rect.height) return
  const d = Math.max(rect.width, rect.height) * 2
  const rip = document.createElement('span')
  rip.className = 'cf-ripple'
  rip.style.width = `${d}px`
  rip.style.height = `${d}px`
  rip.style.left = `${x - rect.left - d / 2}px`
  rip.style.top = `${y - rect.top - d / 2}px`
  const done = () => {
    rip.remove()
    if (!host.querySelector('.cf-ripple')) host.classList.remove('cf-host')
  }
  rip.addEventListener('animationend', done, { once: true })
  // 闸门中途关闭（animation:none）时 animationend 不触发，兜底回收
  setTimeout(done, 600)
  host.classList.add('cf-host')
  host.appendChild(rip)
}

function onPointerDown(e) {
  if (!motionAllowed()) return
  const host = e.target.closest && e.target.closest(SELECTOR)
  if (!usable(host)) return
  spawn(host, e.clientX, e.clientY)
}

function onClick(e) {
  if (e.detail !== 0 || !motionAllowed()) return
  const host = e.target.closest && e.target.closest(SELECTOR)
  if (!usable(host)) return
  const rect = host.getBoundingClientRect()
  spawn(host, rect.left + rect.width / 2, rect.top + rect.height / 2)
}

export function installClickFeedback() {
  document.addEventListener('pointerdown', onPointerDown, { passive: true })
  document.addEventListener('click', onClick, { passive: true })
  return () => {
    document.removeEventListener('pointerdown', onPointerDown)
    document.removeEventListener('click', onClick)
  }
}

export default installClickFeedback