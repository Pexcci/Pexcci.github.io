(() => {
  const navToggle = document.querySelector(".nav-toggle");
  const nav = document.querySelector(".site-nav");
  const followButton = document.querySelector(".follow-button");
  const sidebar = document.querySelector(".sidebar");

  navToggle.addEventListener("click", () => {
    const open = navToggle.getAttribute("aria-expanded") === "true";
    navToggle.setAttribute("aria-expanded", String(!open));
    nav.classList.toggle("open", !open);
  });

  nav.querySelectorAll("a").forEach((link) => link.addEventListener("click", () => {
    navToggle.setAttribute("aria-expanded", "false");
    nav.classList.remove("open");
  }));

  followButton.addEventListener("click", (event) => {
    if (window.innerWidth <= 680 && !sidebar.classList.contains("links-open")) {
      event.preventDefault();
      sidebar.classList.add("links-open");
      followButton.textContent = "Profile links";
    }
  });

  const sections = [...document.querySelectorAll("main section")];
  const links = [...nav.querySelectorAll('a[href^="#"]')];
  const sectionObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      links.forEach((link) => link.classList.toggle("active", link.hash === `#${entry.target.id}`));
    });
  }, { rootMargin: "-25% 0px -65%" });
  sections.forEach((section) => sectionObserver.observe(section));

  document.querySelector("#year").textContent = new Date().getFullYear();

  const catalog = document.querySelector(".resource-groups[data-source]");
  if (catalog && location.protocol.startsWith("http")) {
    fetch(catalog.dataset.source, { cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw new Error("Resource data unavailable");
        return response.json();
      })
      .then((resources) => {
        if (!Array.isArray(resources) || resources.length === 0) return;
        const fragment = document.createDocumentFragment();
        const lists = new Map();
        resources.forEach((resource) => {
          if (!resource?.title || !resource?.url) return;
          const category = resource.category || "课程笔记";
          if (!lists.has(category)) {
            const group = document.createElement("div");
            group.className = "resource-group";
            const heading = document.createElement("h3");
            heading.textContent = category;
            const list = document.createElement("ul");
            list.className = "resource-list";
            group.append(heading, list);
            fragment.append(group);
            lists.set(category, list);
          }
          const item = document.createElement("li");
          const link = document.createElement("a");
          link.href = resource.pageUrl || resource.url;
          if (!resource.pageUrl) {
            link.target = "_blank";
            link.rel = "noreferrer";
          }
          link.textContent = resource.title;
          item.append(link);
          if (resource.pageUrl) {
            const original = document.createElement("a");
            original.className = "resource-original";
            original.href = resource.url;
            original.target = "_blank";
            original.rel = "noreferrer";
            original.textContent = "小红书原文";
            original.setAttribute("aria-label", `${resource.title}的小红书原文`);
            item.append(original);
          }
          if (resource.summary) {
            const summary = document.createElement("p");
            summary.textContent = resource.summary;
            item.append(summary);
          }
          lists.get(category).append(item);
        });
        if (fragment.childElementCount > 0) catalog.replaceChildren(fragment);
      })
      .catch(() => {});
  }

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js").catch(() => {}));
  }
})();
