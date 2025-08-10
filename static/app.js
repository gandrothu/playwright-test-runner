$(function () {
  // Enable drag-and-drop for reordering tests
  $("#sortable").sortable();
  $("#sortable").disableSelection();
});

// Check all button functionality
document.getElementById("checkAllBtn").addEventListener("click", function () {
  const checkboxes = document.querySelectorAll(
    "#testList input[type='checkbox']"
  );
  const allChecked = Array.from(checkboxes).every(
    (checkbox) => checkbox.checked
  );
  checkboxes.forEach((checkbox) => {
    checkbox.checked = !allChecked; // Toggle checked state
  });
  handleCheckboxChange(); // Update ordered tests and button state
});

// Function to handle checkbox change
function handleCheckboxChange() {
  const selectedTests = [];
  document
    .querySelectorAll("#testList input[type='checkbox']:checked")
    .forEach((checkbox) => {
      selectedTests.push(checkbox.value);
    });

  // Populate ordered tests area
  populateOrderedTests(selectedTests);

  // Enable/disable "Run" button based on checkbox selection
  const runOrderedTestsBtn = document.getElementById("runOrderedTestsBtn");
  runOrderedTestsBtn.disabled = selectedTests.length === 0;
}

// Function to populate ordered tests area
function populateOrderedTests(selectedTests) {
  const sortedTests = selectedTests.sort(); // Sort alphabetically
  const sortableList = document.getElementById("sortable");
  sortableList.innerHTML = ""; // Clear previous items

  sortedTests.forEach((test) => {
    const listItem = document.createElement("li");
    listItem.className = "list-group-item";
    listItem.setAttribute("data-test", test);
    listItem.textContent = test;
    sortableList.appendChild(listItem);
  });
}

// Load test names when the page is loaded
async function loadTestNames() {
  const response = await fetch("/get_test_names");
  const testFiles = await response.json();
  const testList = document.getElementById("testList");

  testFiles.forEach((test) => {
    const listItem = document.createElement("li");
    listItem.className = "list-group-item";
    listItem.innerHTML = `<input class="form-check-input me-1" type="checkbox" value="${test}" id="${test}"> ${test}`;
    testList.appendChild(listItem);
  });

  // Attach listeners after populating the test list
  attachCheckboxListeners();
}

// Run ordered tests button
document
  .getElementById("runOrderedTestsBtn")
  .addEventListener("click", function () {
    const orderedTests = [];
    const testType = document.getElementById("testType").value;
    const browserType = document.getElementById("browserType").value;
    const runType = document.getElementById("runType").value;
    document.querySelectorAll("#sortable li").forEach((li) => {
      orderedTests.push(li.getAttribute("data-test"));
    });
    runTests(orderedTests, testType, browserType, runType);
  });
async function runTests(orderedTests, testType, browserType, runType) {
  let emailField = document.getElementById("user_email");
  let email = emailField.value.trim();
  let emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/; // Basic email regex pattern

  // Clear previous error message
  clearErrorMessage();

  if (email === "") {
    showTopErrorMessage("⚠️ Email is required.");
    return;
  } else if (!emailPattern.test(email)) {
    showTopErrorMessage("⚠️ Invalid email format.");
    return;
  }

  const response = await fetch("/run_tests", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      email: email,
      ordered_tests: orderedTests,
      testType: testType,
      browserType: browserType,
      runType: runType,
      env: document.getElementById("environment").value,
      admin_username: document.getElementById("admin_username").value,
      admin_password: document.getElementById("admin_password").value,
      steward_username: document.getElementById("steward_username").value,
      steward_password: document.getElementById("steward_password").value,
      author_username: document.getElementById("author_username").value,
      author_password: document.getElementById("author_password").value,
      user_username: document.getElementById("user_username").value,
      user_password: document.getElementById("user_password").value,
    }),
  });

  console.log(response);

  if (!response.ok) {
    document.getElementById("outputContainer").innerHTML =
      "Error running tests";
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");

  let { done, value } = await reader.read();
  while (!done) {
    document.getElementById("outputContainer").innerHTML += decoder.decode(value, { stream: true });
    ({ done, value } = await reader.read());
  }
}

// Function to show the error message at the top of the page
function showTopErrorMessage(message) {
  // Remove any existing error message
  clearErrorMessage();

  // Create the error message div
  let errorDiv = document.createElement("div");
  errorDiv.id = "topErrorMessage";
  errorDiv.style.position = "fixed";
  errorDiv.style.top = "0";
  errorDiv.style.left = "0";
  errorDiv.style.width = "100%";
  errorDiv.style.backgroundColor = "#ff4d4d"; // Red background
  errorDiv.style.color = "white";
  errorDiv.style.textAlign = "center";
  errorDiv.style.padding = "10px";
  errorDiv.style.fontSize = "16px";
  errorDiv.style.fontWeight = "bold";
  errorDiv.style.zIndex = "1000";
  errorDiv.innerText = message;

  document.body.prepend(errorDiv);

  // Automatically remove the message after 5 to 8 seconds
  setTimeout(clearErrorMessage, Math.random() * (8000 - 5000) + 5000);
}

// Function to clear the error message
function clearErrorMessage() {
  let errorDiv = document.getElementById("topErrorMessage");
  if (errorDiv) {
    errorDiv.remove();
  }
}

// Attach change event to each checkbox
function attachCheckboxListeners() {
  const checkboxes = document.querySelectorAll(
    "#testList input[type='checkbox']"
  );
  checkboxes.forEach((checkbox) => {
    checkbox.addEventListener("change", handleCheckboxChange);
  });
}

// JavaScript to handle saving settings
document
  .getElementById("saveSettingsBtn")
  .addEventListener("click", function () {
    // Close modal
    const modal = bootstrap.Modal.getInstance(
      document.getElementById("settingsModal")
    );
    modal.hide();
  });

// document.getElementById("saveSettingsBtn").addEventListener("click", function () {
//   let emailField = document.getElementById("user_email");
//   let email = emailField.value.trim();
//   let emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/; // Basic email regex pattern

//   // Clear previous error message
//   let errorMessage = document.getElementById("emailError");
//   if (errorMessage) {
//     errorMessage.remove();
//   }

//   if (email === "") {
//     showError(emailField, "Email is required.");
//   } else if (!emailPattern.test(email)) {
//     showError(emailField, "Invalid email format.");
//   } else {
//     // If valid, proceed with saving settings
//     alert("Settings saved successfully!");
//   }
// });

// function showError(inputElement, message) {
//   let errorSpan = document.createElement("span");
//   errorSpan.id = "emailError";
//   errorSpan.style.color = "red";
//   errorSpan.style.display = "block";
//   errorSpan.style.marginTop = "5px";
//   errorSpan.innerText = message;
//   inputElement.parentNode.appendChild(errorSpan);
// }

// Load test names when the page is loaded
window.onload = loadTestNames;
