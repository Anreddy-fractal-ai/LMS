$(function () {
  const csrfToken = $('meta[name="csrf-token"]').attr("content");
  const role = $("body").data("role");
  const $rows = $("#leave-rows");
  let islandTimer;

  function request(options) {
    options.headers = Object.assign({}, options.headers, { "X-CSRFToken": csrfToken });
    return $.ajax(options).fail(function (xhr) {
      if (xhr.status === 401 && xhr.responseJSON?.login_required) {
        window.location.assign("/login");
      }
    });
  }

  function announce(message, kind) {
    const $island = $("#dynamic-island");
    const compactMessage = {
      "Your request is on its way": "Request sent",
      "A little time, approved": "Approved",
      "Decision sent with care": "Decision sent",
      "Request cancelled": "Cancelled",
    }[message] || message;
    $("#island-message").text(window.matchMedia("(max-width: 680px)").matches ? compactMessage : message);
    $island.toggleClass("island-success", kind === "success").addClass("island-open");
    window.clearTimeout(islandTimer);
    islandTimer = window.setTimeout(function () {
      $island.removeClass("island-open island-success");
      $("#island-message").text("Your people, in motion");
    }, 3600);
  }

  function showToast(message, kind) {
    const $toast = $("#toast-message");
    $toast.text(message).toggleClass("toast-error", kind === "error").addClass("toast-visible");
    window.setTimeout(function () { $toast.removeClass("toast-visible toast-error"); }, 3000);
  }

  function celebrateApproval() {
    const $celebration = $("#celebration");
    $celebration.removeClass("celebration-active");
    window.requestAnimationFrame(function () {
      $celebration.addClass("celebration-active");
      window.setTimeout(function () {
        $celebration.removeClass("celebration-active");
      }, 1200);
    });
  }

  function statusBadge(status) {
    const classes = { Pending: "status-pending", Approved: "status-approved", Rejected: "status-rejected" };
    return $("<span>").addClass("status-pill").addClass(classes[status] || "").text(status);
  }

  function renderRows(items) {
    $rows.empty();
    $("#request-count").text(items.length + (items.length === 1 ? " request" : " requests"));
    $("#stat-total").text(items.length);
    $("#stat-pending").text(items.filter((item) => item.status === "Pending").length);
    $("#stat-approved").text(items.filter((item) => item.status === "Approved").length);

    if (!items.length) {
      const $empty = $("<tr>").append($("<td>").addClass("empty-state").attr("colspan", role === "Admin" ? 5 : 4).text("No requests yet. A little breathing room starts here."));
      $rows.append($empty);
      return;
    }

    items.forEach(function (item) {
      const $row = $("<tr>").attr("data-id", item.id);
      if (role === "Admin") $row.append($("<td>").append($("<strong>").text(item.employee_name)));
      $row.append($("<td>").append($("<strong>").text(item.leave_type)).append($("<small>").text(item.reason)));
      $row.append($("<td>").text(item.start_date + "  —  " + item.end_date));
      $row.append($("<td>").append(statusBadge(item.status)));

      const $action = $("<td>");
      if (role === "Admin" && item.status === "Pending") {
        const $comment = $("<input>").attr({ type: "text", maxlength: 1000, placeholder: "Optional note", "aria-label": "Administrator note" }).addClass("decision-comment");
        const $approve = $("<button>").attr({ type: "button", "data-decision": "Approved" }).addClass("table-action approve-action").text("Approve");
        const $reject = $("<button>").attr({ type: "button", "data-decision": "Rejected" }).addClass("table-action reject-action").text("Decline");
        $action.append($comment, $("<div>").addClass("decision-actions").append($approve, $reject));
      } else if (role === "Employee" && item.status === "Pending") {
        const $edit = $("<button>").attr("type", "button").addClass("table-action edit-action").text("Edit");
        const $cancel = $("<button>").attr("type", "button").addClass("table-action reject-action cancel-action").text("Cancel");
        $action.append($edit, $cancel);
      } else {
        $action.text(item.admin_comment || "—");
      }
      $row.append($action);
      $rows.append($row);
    });
  }

  function loadLeaves() {
    const status = $("#status-filter").val();
    const query = status ? { status: status } : {};
    $rows.html('<tr><td class="loading-cell" colspan="5">Loading requests…</td></tr>');
    request({ url: "/client-api/leaves", method: "GET", data: query })
      .done(function (items, _status, xhr) {
        $("#cache-indicator").text("CACHE " + (xhr.getResponseHeader("X-Cache") || "LIVE"));
        renderRows(items);
      })
      .fail(function (xhr) { showToast(xhr.responseJSON?.error || "Could not load requests.", "error"); });
  }

  if (role === "Employee") {
    $("#leave-form").on("submit", function (event) {
      event.preventDefault();
      const $button = $("#submit-leave");
      const id = $("#request-id").val();
      const payload = {
        leave_type: $("#leave-type").val(),
        start_date: $("#start-date").val(),
        end_date: $("#end-date").val(),
        reason: $("#reason").val(),
      };
      $button.prop("disabled", true).addClass("is-loading");
      request({
        url: id ? "/client-api/leaves/" + id : "/client-api/leaves",
        method: id ? "PUT" : "POST",
        contentType: "application/json",
        data: JSON.stringify(payload),
      }).done(function () {
        $("#leave-form")[0].reset();
        $("#request-id").val("");
        $button.find("span:first").text("Send request");
        announce(id ? "Your request is updated" : "Your request is on its way", "success");
        showToast(id ? "Request updated." : "Request submitted.", "success");
        loadLeaves();
      }).fail(function (xhr) {
        showToast(xhr.responseJSON?.error || "Could not save your request.", "error");
      }).always(function () { $button.prop("disabled", false).removeClass("is-loading"); });
    });

    $rows.on("click", ".edit-action", function () {
      const id = $(this).closest("tr").data("id");
      request({ url: "/client-api/leaves/" + id, method: "GET" }).done(function (item) {
        $("#request-id").val(item.id);
        $("#leave-type").val(item.leave_type);
        $("#start-date").val(item.start_date);
        $("#end-date").val(item.end_date);
        $("#reason").val(item.reason);
        $("#submit-leave span:first").text("Save changes");
        document.querySelector("#request-panel").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    $rows.on("click", ".cancel-action", function () {
      const id = $(this).closest("tr").data("id");
      if (!window.confirm("Cancel this pending leave request?")) return;
      request({ url: "/client-api/leaves/" + id, method: "DELETE" }).done(function () {
        announce("Request cancelled", "success");
        showToast("Request cancelled.", "success");
        loadLeaves();
      }).fail(function (xhr) { showToast(xhr.responseJSON?.error || "Could not cancel request.", "error"); });
    });
  } else {
    $("#status-filter, #refresh-button").on("change click", loadLeaves);
    $rows.on("click", ".table-action[data-decision]", function () {
      const $row = $(this).closest("tr");
      const id = $row.data("id");
      const decision = $(this).data("decision");
      const comment = $row.find(".decision-comment").val();
      const $buttons = $row.find("button").prop("disabled", true);
      request({
        url: "/client-api/leaves/" + id + "/decision",
        method: "PATCH",
        contentType: "application/json",
        data: JSON.stringify({ status: decision, admin_comment: comment }),
      }).done(function () {
        if (decision === "Approved") celebrateApproval();
        announce(decision === "Approved" ? "A little time, approved" : "Decision sent with care", "success");
        showToast("Request " + decision.toLowerCase() + ".", "success");
        loadLeaves();
      }).fail(function (xhr) {
        showToast(xhr.responseJSON?.error || "Could not record this decision.", "error");
        $buttons.prop("disabled", false);
      });
    });
  }

  $("#logout-button").on("click", function () {
    request({ url: "/client-api/logout", method: "POST" }).always(function () {
      window.location.assign("/login");
    });
  });

  loadLeaves();
});