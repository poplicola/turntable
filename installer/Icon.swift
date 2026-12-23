// Render the same 48 x 40 record and needle as the browser editor at each Mac icon size.
import AppKit

let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let ink = NSColor(srgbRed: 25 / 255, green: 35 / 255, blue: 37 / 255, alpha: 1)
let paper = NSColor(srgbRed: 246 / 255, green: 244 / 255, blue: 234 / 255, alpha: 1)
let orange = NSColor(srgbRed: 234 / 255, green: 82 / 255, blue: 40 / 255, alpha: 1)

func icon(_ size: Int) throws -> Data {
  let bitmap = NSBitmapImageRep(
    bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size,
    bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
    colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState()
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)!
  defer { NSGraphicsContext.restoreGraphicsState() }
  let canvas = NSGraphicsContext.current!.cgContext
  let unit = CGFloat(size) / 80
  canvas.scaleBy(x: unit, y: unit)
  paper.setFill()
  let tile = NSBezierPath(
    roundedRect: NSRect(x: 7, y: 7, width: 66, height: 66),
    xRadius: 15, yRadius: 15)
  canvas.saveGState()
  canvas.setShadow(
    offset: CGSize(width: 0, height: -unit), blur: 2 * unit,
    color: ink.withAlphaComponent(0.35).cgColor)
  tile.fill()
  canvas.restoreGState()
  canvas.translateBy(x: 16, y: 60)
  canvas.scaleBy(x: 1, y: -1)
  for (radius, color) in [(CGFloat(19), ink), (10, orange), (3, paper)] {
    color.setFill()
    NSBezierPath(
      ovalIn: NSRect(x: 19 - radius, y: 20 - radius, width: 2 * radius, height: 2 * radius)
    ).fill()
  }
  let arm = NSBezierPath()
  arm.move(to: NSPoint(x: 45, y: 5))
  arm.line(to: NSPoint(x: 45, y: 23))
  arm.line(to: NSPoint(x: 30, y: 34))
  arm.lineCapStyle = .round
  arm.lineJoinStyle = .round
  for (width, color) in [(CGFloat(9), paper), (5, ink)] {
    color.setStroke()
    arm.lineWidth = width
    arm.stroke()
  }
  let needle = NSBezierPath()
  needle.move(to: NSPoint(x: 34, y: 23))
  needle.line(to: NSPoint(x: 40, y: 31))
  needle.line(to: NSPoint(x: 30, y: 39))
  needle.line(to: NSPoint(x: 24, y: 31))
  needle.close()
  orange.setFill()
  needle.fill()
  return bitmap.representation(using: .png, properties: [:])!
}

for edge in [16, 32, 128, 256, 512] {
  for scale in [1, 2] {
    let suffix = scale == 1 ? "" : "@2x"
    let output = root.appendingPathComponent("icon_\(edge)x\(edge)\(suffix).png")
    try icon(edge * scale).write(to: output)
  }
}
