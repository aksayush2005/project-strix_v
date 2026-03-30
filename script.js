const actionDescriptions = {
  log: "Monitoring recommended while spread remains localized. Evidence continues to accumulate for higher-confidence action.",
  alert: "Moderator alert recommended. The system sees early community propagation with moderate confidence and low takedown cost.",
  takedown: "Automated takedown package is ready. Multimodal evidence and watermark recovery cross the enforcement threshold.",
  escalate: "Escalation recommended. Watermark attribution suggests a high-value leak source and broader downstream propagation risk.",
};

const queueItems = document.querySelectorAll(".queue-item");
const output = document.querySelector("#action-output");

queueItems.forEach((item) => {
  item.addEventListener("click", () => {
    queueItems.forEach((button) => button.classList.remove("is-active"));
    item.classList.add("is-active");
    output.textContent = actionDescriptions[item.dataset.target] || "";
  });
});
