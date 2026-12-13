$(function () {
  const csrfToken = $('meta[name="csrf-token"]').attr("content");
  const $form = $("#login-form");
  const $button = $form.find("button[type='submit']");
  const $message = $("#login-message");

  $form.on("submit", function (event) {
    event.preventDefault();
    $message.removeClass("visible").text("");
    $button.prop("disabled", true).addClass("is-loading").find("span:first").text("Checking...");

    $.ajax({
      url: "/client-api/login",
      method: "POST",
      contentType: "application/json",
      headers: { "X-CSRFToken": csrfToken },
      data: JSON.stringify({ email: $("#email").val(), password: $("#password").val() }),
    }).done(function () {
      window.location.assign("/dashboard");
    }).fail(function (xhr) {
      $message.text(xhr.responseJSON?.error || "Sign-in failed. Please try again.").addClass("visible");
      $button.prop("disabled", false).removeClass("is-loading").find("span:first").text("Continue");
    });
  });
});