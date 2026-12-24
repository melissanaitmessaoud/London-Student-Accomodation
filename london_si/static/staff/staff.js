// Turns plain status words in tables and record pages into coloured pills.
(function () {
  var tones = {
    good: ["sent", "passed", "held", "refunded", "active", "available", "accepted", "confirmed", "paid", "verified", "valid", "completed", "resolved", "signed", "closed", "returned"],
    wait: ["to complete", "to confirm", "unpaid", "to collect", "partially refunded", "open", "in review", "to qualify", "planned", "waiting for provider / part", "pending", "incomplete", "under review", "submitted", "waiting list", "waitlisted", "temporarily reserved", "being prepared", "draft", "partially paid", "new", "assigned", "in progress", "to be signed"],
    bad: ["rejected", "overdue", "cancelled", "declined", "expired", "failed", "unavailable", "under maintenance"],
    plain: ["ended", "inactive", "occupied", "withdrawn"]
  };
  document.querySelectorAll("main .table td, main .record-card dd").forEach(function (cell) {
    if (cell.children.length) return;
    var text = cell.textContent.trim();
    Object.keys(tones).some(function (tone) {
      if (tones[tone].indexOf(text.toLowerCase()) === -1) return false;
      var pill = document.createElement("span");
      pill.className = "pill " + tone;
      pill.textContent = text;
      cell.textContent = "";
      cell.appendChild(pill);
      return true;
    });
  });
})();
