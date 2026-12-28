(function () {
  const card = document.getElementById("qrCard");
  const button = document.getElementById("qrDownloadBtn");
  const regenerateForm = document.getElementById("qrRegenerateForm");
  const printButton = document.getElementById("qrPrintBtn");
  if (printButton) {
    printButton.addEventListener("click", () => window.print());
  }
  if (regenerateForm) {
    regenerateForm.addEventListener("submit", (event) => {
      const confirmed = window.confirm(
        "Regenerate your emergency QR image links? Previously shared image links will stop working; printed copies keep their saved details."
      );
      if (!confirmed) event.preventDefault();
    });
  }
  if (!card || !button) return;

  const CARD_WIDTH = 340;
  const SCALE = 2;
  const FONT = '"Inter", "Helvetica Neue", Arial, sans-serif';
  const BORDER = 3;
  const RADIUS = 24;
  const PAD_X = 22;
  const PAD_TOP = 24;
  const PAD_BOTTOM = 22;

  const HEARTBEAT_SEGMENTS = [
    {
      color: "#2F68B8",
      points: [
        [2, 12], [58, 12], [68, 12], [74, 4],
        [82, 20], [90, 8], [96, 12], [110, 12],
      ],
    },
    {
      color: "#D32F2F",
      points: [
        [110, 12], [130, 12], [136, 5], [144, 19],
        [151, 9], [156, 12], [218, 12],
      ],
    },
  ];

  const loadImage = (src) =>
    new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error("Could not load " + src));
      img.src = src;
    });

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawTrackedText(ctx, text, centerX, y, spacing) {
    let total = 0;
    for (const ch of text) total += ctx.measureText(ch).width + spacing;
    total -= spacing;
    let x = centerX - total / 2;
    ctx.textAlign = "left";
    for (const ch of text) {
      ctx.fillText(ch, x, y);
      x += ctx.measureText(ch).width + spacing;
    }
  }

  function trackedWidth(ctx, text, spacing) {
    let total = 0;
    for (const ch of text) total += ctx.measureText(ch).width + spacing;
    return total - spacing;
  }

  function drawHeartbeat(ctx, centerX, top, width) {
    const scale = width / 220;
    ctx.save();
    ctx.translate(centerX - width / 2, top);
    ctx.scale(scale, scale);
    ctx.lineWidth = 2.4;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (const segment of HEARTBEAT_SEGMENTS) {
      ctx.strokeStyle = segment.color;
      ctx.beginPath();
      segment.points.forEach(([px, py], index) => {
        if (index === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      ctx.stroke();
    }
    ctx.restore();
  }

  async function renderCard() {
    const [logo, qr] = await Promise.all([
      loadImage(card.dataset.logo),
      loadImage(card.dataset.qr),
    ]);
    if (document.fonts && document.fonts.ready) {
      try {
        await document.fonts.ready;
      } catch (error) {
        // Fall back to system fonts if font loading is unavailable.
      }
    }

    const name = card.dataset.name || "MediLink Patient";
    const centerX = CARD_WIDTH / 2;
    const contentWidth = CARD_WIDTH - 2 * (BORDER + PAD_X);

    const nameFont = `800 17px ${FONT}`;
    const brandFont = `700 15.5px ${FONT}`;
    const eyebrowFont = `800 12.5px ${FONT}`;
    const pillFont = `800 12.5px ${FONT}`;

    const heartbeatWidth = 150;
    const heartbeatHeight = (heartbeatWidth * 24) / 220;
    const frameSide = 284;
    const pillHeight = 33;

    let cursor = BORDER + PAD_TOP;
    const nameTop = cursor;
    cursor += 20 + 10;
    const brandTop = cursor;
    cursor += 26 + 14;
    const eyebrowTop = cursor;
    cursor += 14 + 10;
    const heartbeatTop = cursor;
    cursor += heartbeatHeight + 14;
    const frameTop = cursor;
    cursor += frameSide + 16;
    const pillTop = cursor;
    cursor += pillHeight;
    const cardHeight = Math.ceil(cursor + PAD_BOTTOM + BORDER);

    const canvas = document.createElement("canvas");
    canvas.width = CARD_WIDTH * SCALE;
    canvas.height = cardHeight * SCALE;
    const ctx = canvas.getContext("2d");
    ctx.scale(SCALE, SCALE);

    roundRect(ctx, BORDER / 2, BORDER / 2, CARD_WIDTH - BORDER, cardHeight - BORDER, RADIUS);
    ctx.fillStyle = "#ffffff";
    ctx.fill();

    // Patient name
    ctx.fillStyle = "#162238";
    ctx.font = nameFont;
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    ctx.fillText(name, centerX, nameTop + 15, contentWidth);

    // MediLink logo and brand
    ctx.font = brandFont;
    const brandText = "MediLink";
    const brandTextWidth = ctx.measureText(brandText).width;
    const logoSize = 26;
    const brandGap = 8;
    const brandLeft = centerX - (logoSize + brandGap + brandTextWidth) / 2;
    const logoCx = brandLeft + logoSize / 2;
    const brandCy = brandTop + logoSize / 2;

    ctx.save();
    ctx.beginPath();
    ctx.arc(logoCx, brandCy, logoSize / 2, 0, Math.PI * 2);
    ctx.clip();
    ctx.drawImage(logo, brandLeft, brandTop, logoSize, logoSize);
    ctx.restore();

    ctx.beginPath();
    ctx.arc(logoCx, brandCy, logoSize / 2, 0, Math.PI * 2);
    ctx.strokeStyle = "#e6ecf4";
    ctx.lineWidth = 1;
    ctx.stroke();

    ctx.fillStyle = "#162238";
    ctx.font = brandFont;
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(brandText, brandLeft + logoSize + brandGap, brandCy + 0.5);

    // Eyebrow
    ctx.fillStyle = "#162238";
    ctx.font = eyebrowFont;
    ctx.textBaseline = "alphabetic";
    drawTrackedText(ctx, "EMERGENCY MEDICAL INFO", centerX, eyebrowTop + 11, 1.5);

    // Heartbeat line
    drawHeartbeat(ctx, centerX, heartbeatTop, heartbeatWidth);

    // QR code frame
    const frameX = centerX - frameSide / 2;
    roundRect(ctx, frameX, frameTop, frameSide, frameSide, 18);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = "#d9e6f2";
    ctx.lineWidth = 1;
    ctx.stroke();

    const qrInset = 12;
    const qrSide = frameSide - qrInset * 2;
    ctx.drawImage(qr, frameX + qrInset, frameTop + qrInset, qrSide, qrSide);

    // Scan pill
    ctx.font = pillFont;
    const pillLabel = "SCAN FOR INFO";
    const pillTracking = 1.3;
    const labelWidth = trackedWidth(ctx, pillLabel, pillTracking);
    const crossSize = 17;
    const pillGap = 8;
    const pillPadX = 18;
    const pillWidth = pillPadX * 2 + crossSize + pillGap + labelWidth;
    const pillX = centerX - pillWidth / 2;

    roundRect(ctx, pillX, pillTop, pillWidth, pillHeight, pillHeight / 2);
    ctx.fillStyle = "#fef2f2";
    ctx.fill();
    ctx.strokeStyle = "#fecaca";
    ctx.lineWidth = 1;
    ctx.stroke();

    const crossCx = pillX + pillPadX + crossSize / 2;
    const crossCy = pillTop + pillHeight / 2;
    ctx.beginPath();
    ctx.arc(crossCx, crossCy, crossSize / 2, 0, Math.PI * 2);
    ctx.fillStyle = "#d32f2f";
    ctx.fill();

    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 2;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(crossCx - 4, crossCy);
    ctx.lineTo(crossCx + 4, crossCy);
    ctx.moveTo(crossCx, crossCy - 4);
    ctx.lineTo(crossCx, crossCy + 4);
    ctx.stroke();

    ctx.fillStyle = "#b91c1c";
    ctx.font = pillFont;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    let labelX = pillX + pillPadX + crossSize + pillGap;
    for (const ch of pillLabel) {
      ctx.fillText(ch, labelX, crossCy + 0.5);
      labelX += ctx.measureText(ch).width + pillTracking;
    }

    // Card border on top
    roundRect(ctx, BORDER / 2, BORDER / 2, CARD_WIDTH - BORDER, cardHeight - BORDER, RADIUS);
    ctx.strokeStyle = "#162238";
    ctx.lineWidth = BORDER;
    ctx.stroke();

    return canvas;
  }

  function canvasToBlob(canvas) {
    return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  }

  button.addEventListener("click", async (event) => {
    event.preventDefault();
    if (button.dataset.busy === "1") return;
    button.dataset.busy = "1";
    try {
      const canvas = await renderCard();
      const blob = await canvasToBlob(canvas);
      if (!blob) throw new Error("PNG export failed");
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "medilink-emergency-card.png";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      console.error("Card download failed, falling back to QR image:", error);
      window.location.href = button.href;
    } finally {
      delete button.dataset.busy;
    }
  });
})();
