import { useEffect, useRef, useState, useCallback } from 'react'

/**
 * Handles camera/mic permission + live preview binding.
 *
 * FIX: the <video> element that shows the live preview only mounts AFTER
 * permissionGranted becomes true (it lives behind a "Grant Access" screen).
 * Previously the stream was attached directly to videoRef.current inside
 * requestPermissions(), which ran BEFORE React had mounted the <video> tag —
 * so videoRef.current was still null and the stream was silently dropped,
 * leaving a black preview even though the permission prompt worked.
 *
 * Fix: keep the MediaStream in state, and use a separate effect that
 * (re)attaches it to videoRef.current on every relevant render. That effect
 * fires again once the <video> element actually mounts, so the stream is
 * always bound correctly regardless of render order.
 */
export function useMediaDevices() {
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const [stream, setStream] = useState(null)
  const [permissionGranted, setPermissionGranted] = useState(false)
  const [error, setError] = useState(null)

  const requestPermissions = useCallback(async () => {
    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true })
      streamRef.current = mediaStream
      setStream(mediaStream)
      setPermissionGranted(true)
      setError(null)
      return mediaStream
    } catch (err) {
      if (err && err.name === 'NotAllowedError') {
        setError('Camera/microphone access was denied. Please allow access in your browser settings and try again.')
      } else if (err && err.name === 'NotFoundError') {
        setError('No camera or microphone was found on this device.')
      } else {
        setError('Camera and microphone access is required to start the interview.')
      }
      setPermissionGranted(false)
      throw err
    }
  }, [])

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
    setStream(null)
  }, [])

  // Re-attach the stream to the <video> element whenever either changes.
  // This runs again once the video element mounts (right after
  // permissionGranted flips), which is what actually fixes the bug.
  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.srcObject = stream || null
    }
  }, [stream, permissionGranted])

  useEffect(() => {
    return () => stopStream()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return { videoRef, permissionGranted, error, requestPermissions, stopStream }
}
