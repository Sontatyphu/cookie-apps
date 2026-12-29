import AppKit
import CoreGraphics

// Usage: swift draw_icon.swift <outdir>
let outDir = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "."

func color(_ hex: UInt32, _ a: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xff) / 255,
            green: CGFloat((hex >> 8) & 0xff) / 255,
            blue: CGFloat(hex & 0xff) / 255, alpha: a)
}

func savePNG(_ ctx: CGContext, _ name: String) {
    let img = ctx.makeImage()!
    let rep = NSBitmapImageRep(cgImage: img)
    let data = rep.representation(using: .png, properties: [:])!
    try! data.write(to: URL(fileURLWithPath: "\(outDir)/\(name)"))
}

func makeContext(_ size: Int) -> CGContext {
    let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpace(name: CGColorSpace.sRGB)!,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.setShouldAntialias(true)
    ctx.interpolationQuality = .high
    return ctx
}

// Wobbly cookie outline.
func cookiePath(center c: CGPoint, radius r: CGFloat) -> CGPath {
    let p = CGMutablePath()
    let n = 240
    for i in 0...n {
        let t = CGFloat(i) / CGFloat(n) * 2 * .pi
        let rr = r * (1 + 0.018 * sin(7 * t + 0.6) + 0.011 * sin(13 * t + 1.9) + 0.006 * sin(23 * t))
        let pt = CGPoint(x: c.x + rr * cos(t), y: c.y + rr * sin(t))
        i == 0 ? p.move(to: pt) : p.addLine(to: pt)
    }
    p.closeSubpath()
    return p
}

// Irregular chocolate chip blob.
func chipPath(center c: CGPoint, radius r: CGFloat, seed: CGFloat) -> CGPath {
    let p = CGMutablePath()
    let n = 60
    for i in 0...n {
        let t = CGFloat(i) / CGFloat(n) * 2 * .pi
        let rr = r * (1 + 0.16 * sin(3 * t + seed) + 0.08 * sin(5 * t + seed * 2.3))
        let pt = CGPoint(x: c.x + rr * cos(t) * 1.08, y: c.y + rr * sin(t) * 0.92)
        i == 0 ? p.move(to: pt) : p.addLine(to: pt)
    }
    p.closeSubpath()
    return p
}

// ---- Geometry (in a 1024 design space) ----
let S: CGFloat = 1024
let cookieC = CGPoint(x: 492, y: 482)
let cookieR: CGFloat = 276
let biteDir: CGFloat = .pi / 4                       // top-right
let biteEdge = CGPoint(x: cookieC.x + cookieR * cos(biteDir), y: cookieC.y + cookieR * sin(biteDir))
let biteCircles: [(CGPoint, CGFloat)] = [
    (CGPoint(x: biteEdge.x + 14, y: biteEdge.y + 14), 74),
    (CGPoint(x: biteEdge.x - 62, y: biteEdge.y + 58), 50),
    (CGPoint(x: biteEdge.x + 58, y: biteEdge.y - 62), 50),
]
let chips: [(CGFloat, CGFloat, CGFloat, CGFloat)] = [   // x, y, r, seed
    (360, 600, 40, 0.3), (520, 560, 34, 1.7), (300, 450, 36, 2.9),
    (450, 400, 44, 4.1), (600, 430, 36, 5.2), (380, 290, 38, 0.9),
    (540, 290, 32, 3.3), (650, 330, 26, 2.2), (278, 352, 24, 4.7),
    (470, 670, 26, 1.1),
]

func drawCookieBody(_ ctx: CGContext, scale k: CGFloat, template: Bool) {
    ctx.saveGState()
    ctx.scaleBy(x: k, y: k)

    // Cookie minus bite (even-odd clip with the bite circles).
    let biteUnion = CGMutablePath()
    for (c, r) in biteCircles { biteUnion.addEllipse(in: CGRect(x: c.x - r, y: c.y - r, width: 2 * r, height: 2 * r)) }
    let body = cookiePath(center: cookieC, radius: cookieR).subtracting(biteUnion, using: .winding)

    // Clip: everything except the bite area.
    let outside = CGMutablePath()
    outside.addRect(CGRect(x: -10, y: -10, width: S + 20, height: S + 20))
    outside.addPath(biteUnion)
    ctx.addPath(outside)
    ctx.clip(using: .evenOdd)

    if template {
        ctx.addPath(body)
        ctx.setFillColor(color(0x000000))
        ctx.fillPath()
        // Chips punched out.
        ctx.setBlendMode(.clear)
        for ch in chips where ch.2 >= 36 {
            ctx.addPath(chipPath(center: CGPoint(x: ch.0, y: ch.1), radius: ch.2 * 1.15, seed: ch.3))
            ctx.fillPath()
        }
        ctx.restoreGState()
        return
    }

    // Soft drop shadow under the cookie.
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -18), blur: 40, color: color(0x6B3A12, 0.35))
    ctx.addPath(body)
    ctx.setFillColor(color(0xD99A4E))
    ctx.fillPath()
    ctx.restoreGState()

    // Golden radial fill.
    ctx.saveGState()
    ctx.addPath(body)
    ctx.clip()
    let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB),
                       colors: [color(0xF6C77E), color(0xE6A65A), color(0xC07E36)] as CFArray,
                       locations: [0, 0.6, 1])!
    ctx.drawRadialGradient(g, startCenter: CGPoint(x: cookieC.x - 70, y: cookieC.y + 90), startRadius: 10,
                           endCenter: cookieC, endRadius: cookieR * 1.08, options: [.drawsAfterEndLocation])

    // Baked speckles.
    let speckles: [(CGFloat, CGFloat, CGFloat)] = (0..<70).map { i in
        let a = CGFloat(i) * 2.399963
        let d = sqrt(CGFloat(i) / 70) * cookieR * 0.92
        return (cookieC.x + d * cos(a), cookieC.y + d * sin(a), CGFloat(3 + (i * 7) % 6))
    }
    for s in speckles {
        ctx.setFillColor(color(0xA9692A, 0.28))
        ctx.fillEllipse(in: CGRect(x: s.0 - s.2, y: s.1 - s.2, width: 2 * s.2, height: 2 * s.2))
    }

    // Toasted rim.
    ctx.addPath(body)
    ctx.setStrokeColor(color(0xA8662A, 0.55))
    ctx.setLineWidth(14)
    ctx.strokePath()

    // Chocolate chips with highlight.
    for ch in chips {
        let c = CGPoint(x: ch.0, y: ch.1)
        ctx.addPath(chipPath(center: c, radius: ch.2, seed: ch.3))
        ctx.setFillColor(color(0x4A2716))
        ctx.fillPath()
        ctx.addPath(chipPath(center: CGPoint(x: c.x - ch.2 * 0.22, y: c.y + ch.2 * 0.25), radius: ch.2 * 0.38, seed: ch.3 + 1))
        ctx.setFillColor(color(0x8A5236, 0.85))
        ctx.fillPath()
    }
    ctx.restoreGState()

    ctx.restoreGState()
}

func drawWaves(_ ctx: CGContext, scale k: CGFloat, template: Bool) {
    ctx.saveGState()
    ctx.scaleBy(x: k, y: k)
    let origin = CGPoint(x: biteEdge.x - 10, y: biteEdge.y - 10)
    let radii: [CGFloat] = template ? [125, 190] : [118, 172, 226]
    let alphas: [CGFloat] = [1, 0.75, 0.5]
    ctx.setLineCap(.round)
    for (i, r) in radii.enumerated() {
        ctx.addArc(center: origin, radius: r, startAngle: biteDir - 0.42, endAngle: biteDir + 0.42, clockwise: false)
        ctx.setStrokeColor(template ? color(0x000000) : color(0x5A2F17, alphas[i]))
        ctx.setLineWidth(template ? 46 : 28)
        ctx.strokePath()
    }
    ctx.restoreGState()
}

// ---- App icon (1024) ----
do {
    let ctx = makeContext(1024)
    let tile = CGRect(x: 100, y: 100, width: 824, height: 824)
    let tilePath = CGPath(roundedRect: tile, cornerWidth: 186, cornerHeight: 186, transform: nil)

    // Tile shadow.
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -12), blur: 28, color: color(0x000000, 0.28))
    ctx.addPath(tilePath)
    ctx.setFillColor(color(0xFFE7C4))
    ctx.fillPath()
    ctx.restoreGState()

    // Cream gradient background.
    ctx.saveGState()
    ctx.addPath(tilePath)
    ctx.clip()
    let bg = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB),
                        colors: [color(0xFFF6E6), color(0xFFDDB0)] as CFArray, locations: [0, 1])!
    ctx.drawLinearGradient(bg, start: CGPoint(x: 512, y: 924), end: CGPoint(x: 512, y: 100), options: [])
    drawWaves(ctx, scale: 1, template: false)
    drawCookieBody(ctx, scale: 1, template: false)

    // Crumbs falling from the bite.
    for (x, y, r) in [(728.0, 632.0, 8.0), (748.0, 604.0, 5.5), (706.0, 610.0, 4.5)] as [(CGFloat, CGFloat, CGFloat)] {
        ctx.setFillColor(color(0xD99A4E))
        ctx.fillEllipse(in: CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r))
    }
    // Inner highlight on the tile edge.
    ctx.addPath(tilePath)
    ctx.setStrokeColor(color(0xFFFFFF, 0.5))
    ctx.setLineWidth(4)
    ctx.strokePath()
    ctx.restoreGState()

    savePNG(ctx, "icon_1024x1024.png")
}

// ---- Menu bar template (16 @1x, 32 @2x) ----
for px in [16, 32] {
    let big = 512
    let ctx = makeContext(big)
    // Fit the cookie+waves region (approx 180..870) into the canvas.
    ctx.saveGState()
    let region: CGFloat = 730
    let k = CGFloat(big) / region
    ctx.scaleBy(x: k, y: k)
    ctx.translateBy(x: -185, y: -180)
    drawWaves(ctx, scale: 1, template: true)
    drawCookieBody(ctx, scale: 1, template: true)
    ctx.restoreGState()
    // Downscale.
    let src = ctx.makeImage()!
    let out = makeContext(px)
    out.interpolationQuality = .high
    out.draw(src, in: CGRect(x: 0, y: 0, width: px, height: px))
    savePNG(out, "menubar_\(px).png")
}
print("done")
