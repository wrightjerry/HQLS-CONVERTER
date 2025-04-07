import React, { useState, useRef } from "react";
import axios from "axios";
import JSZip from "jszip";
import { saveAs } from "file-saver";

const FileUpload = () => {
  const [files, setFiles] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [selectedConversion, setSelectedConversion] =
    useState("Select Conversion");
  const [errorMessage, setErrorMessage] = useState("");
  const [progress, setProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);

  const supportedFileTypes = {
    "DOC-TO-XLSX": [".doc", ".docx"],
    "PDF-TO-XLSX": [".pdf"],
    "HTML-TO-XLSX": [".html", ".htm"],
    "JSON-TO-XLSX": [".json"],
    "PO-TO-XLSX": [".po"],
    "XLS-TO-XLSX": [".xls"],
    "TMX-TO-XLSX": [".tmx"],
  };

  const checkJobStatus = async (jobId) => {
    try {
      const response = await axios.get(
        `${process.env.REACT_APP_API_URL}/status/${jobId}`
      );
      return response.data;
    } catch (error) {
      console.error("Error checking job status:", error);
      return { status: "FAILURE", error: error.message };
    }
  };

  const pollJobStatus = async (jobIds, initialFiles) => {
    const interval = 20000; // Poll every 20 seconds
    const timeout = 10 * 60 * 1000; // Stop polling after 10 minutes
    const startTime = Date.now();

    let filesForMerging = initialFiles;

    const pollingInterval = setInterval(async () => {
      try {
        // Fetch the status of the batch job
        const statuses = await Promise.all(
          jobIds.map((id) => checkJobStatus(id))
        );

        console.log("Job statuses:", statuses);

        // Check if all jobs are completed
        const allCompleted = statuses.every(
          (status) => status.status === "SUCCESS" || status.status === "FAILURE"
        );

        if (allCompleted || Date.now() - startTime > timeout) {
          clearInterval(pollingInterval); // Stop polling

          if (allCompleted) {
            const convertedFiles = statuses
              .filter((status) => status.status === "SUCCESS" && status.result)
              .flatMap((status) =>
                (status.result || []).map((url) => {
                  const fileName = url.split("/").pop().split("?")[0]; // Extract file name from URL
                  return {
                    convertedName: fileName,
                    convertedUrl: url,
                  };
                })
              );

            console.log("Converted files:", convertedFiles);
            console.log("Files before merging (passed-in):", filesForMerging);

            // Merge files by matching filenames
            const updatedFiles = filesForMerging.map((file) => {
              const expectedConvertedName = file.filename.replace(
                /\.[^/.]+$/,
                ".xlsx"
              );
              const convertedFile = convertedFiles.find(
                (converted) => converted.convertedName === expectedConvertedName
              );
              return {
                ...file,
                convertedName: convertedFile?.convertedName,
                convertedUrl: convertedFile?.convertedUrl,
              };
            });

            console.log("Updated files after merging:", updatedFiles);

            // Update state with merged files
            setUploadedFiles(updatedFiles);

            // Handle failures if any
            const failedJobs = statuses.filter(
              (status) => status.status === "FAILURE"
            );
            if (failedJobs.length > 0) {
              setErrorMessage(
                `Some jobs failed: ${failedJobs
                  .map((job) => job.error || "Unknown error")
                  .join(", ")}`
              );
            }

            console.log("Final merged files:", updatedFiles);
          } else {
            console.error("Polling timed out before all jobs were completed.");
          }
        }
      } catch (error) {
        console.error("Error polling job statuses:", error);
        clearInterval(pollingInterval); // Stop polling on error
      }
    }, interval);
  };

  // Handler for file input changes
  const handleFileChange = (event) => {
    if (!event.target.files) {
      setErrorMessage("No files selected.");
      return;
    }

    const selectedFiles = Array.from(event.target.files);

    // Validate file types based on the selected conversion type
    const validExtensions = supportedFileTypes[selectedConversion] || [];
    const invalidFiles = selectedFiles.filter(
      (file) =>
        !validExtensions.some((ext) => file.name.toLowerCase().endsWith(ext))
    );

    if (invalidFiles.length > 0) {
      // Log invalid file names in the console
      console.error(
        `Invalid file types for ${selectedConversion}: ${invalidFiles
          .map((file) => file.name)
          .join(", ")}`
      );

      // Display only the valid extensions message on the frontend
      setErrorMessage(
        `Please upload files with the following extensions: ${validExtensions.join(
          ", "
        )}.`
      );
      return;
    }

    // Check if the number of selected files exceeds the limit
    if (selectedFiles.length > 50) {
      setErrorMessage("You can only upload up to 50 files at a time.");
      setFiles([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = null; // Reset the file input field
      }
      return;
    }

    setErrorMessage(""); // Clear any previous error messages
    setFiles(selectedFiles);

    // Debugging: Log the updated files state
    console.log("Files state after selection:", selectedFiles);
  };

  // Function to upload files with progress monitoring
  const uploadFiles = async () => {
    setProgress(0);
    setIsUploading(true);
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    formData.append("conversion_type", selectedConversion);

    try {
      const response = await axios.post(
        `${process.env.REACT_APP_API_URL}/upload`,
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" },
          onUploadProgress: (progressEvent) => {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            );
            setProgress(percentCompleted);
          },
        }
      );

      // Debugging: Log the backend response
      console.log("Backend response:", response.data);

      const jobIds = response.data.job_id ? [response.data.job_id] : [];
      const fileBatch = (response.data.file_batch || []).map((file) => ({
        filename: file.filename,
        cloudinary_url: file.cloudinary_url,
        public_id: file.public_id,
      }));

      // Debugging: Log the fileBatch
      console.log("File batch:", fileBatch);

      setUploadedFiles(fileBatch);

      // Debugging: Log the uploadedFiles state
      console.log("Uploaded files:", fileBatch);

      // Call pollJobStatus to monitor job statuses
      if (jobIds.length > 0) {
        pollJobStatus(jobIds, fileBatch);
      }
    } catch (error) {
      console.error("Upload failed:", error);
      setErrorMessage("Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
    }
  };

  // Handler for dropdown item click
  const handleDropdownItemClick = (conversionType) => {
    setSelectedConversion(conversionType);
    setShowDropdown(false);
  };

  // Function to download all files as a zip
  const downloadAllFiles = async () => {
    const zip = new JSZip();
    const folder = zip.folder("converted_files");

    try {
      const publicIds = []; // Collect all public IDs for batch deletion

      for (const file of uploadedFiles) {
        try {
          // Ensure the file has a valid name, URL, and public_id
          if (!file.convertedName || !file.convertedUrl || !file.public_id) {
            console.error(`Invalid file: ${JSON.stringify(file)}`);
            continue;
          }

          // Download the converted file from Cloudinary
          const response = await axios.get(file.convertedUrl, {
            responseType: "blob",
          });

          // Add the file to the ZIP folder
          folder.file(file.convertedName, response.data);

          // Add the original public ID to the list for batch deletion
          publicIds.push(file.public_id);
        } catch (error) {
          console.error(
            `Failed to download file: ${file.convertedName}`,
            error
          );
        }
      }

      // Debugging: Log the public IDs before sending the request
      console.log("Public IDs for batch deletion:", publicIds);

      // Send a batch deletion request to the backend
      if (publicIds.length > 0) {
        try {
          const deleteResponse = await axios.post(
            `${process.env.REACT_APP_API_URL}/delete`,
            { public_ids: publicIds },
            { headers: { "Content-Type": "application/json" } }
          );
          console.log("Batch deletion response:", deleteResponse.data);
        } catch (error) {
          console.error("Batch deletion failed:", error);
        }
      }

      // Generate and save the ZIP file
      zip.generateAsync({ type: "blob" }).then((content) => {
        saveAs(content, "converted_files.zip");
      });
    } catch (error) {
      console.error("Download failed:", error);
      alert("Download failed: " + error.message);
    }
  };

  // -------------------------------
  // Inline Style Objects
  // -------------------------------
  const outerContainerStyle = {
    fontFamily: "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
    backgroundColor: "#f0f2f5",
    minHeight: "100vh",
    paddingBottom: "40px",
  };

  // Updated header style including flex styling for image and text
  const headerStyle = {
    position: "fixed",
    top: "0",
    left: "0",
    width: "100%",
    padding: "20px 40px",
    background: "linear-gradient(90deg,rgb(227, 206, 206),rgb(226, 27, 27))",
    color: "#fff",
    fontSize: "24px",
    fontWeight: "bold",
    zIndex: 1000,
    boxShadow: "0 2px 10px rgba(0, 0, 0, 0.1)",
    display: "flex",
    alignItems: "center",
  };

  // Style for the logo image
  const logoStyle = {
    width: "150px", // Adjust the width as needed
    height: "80px", // Adjust the height as needed
    marginRight: "10px",
  };

  const headerTextStyle = {
    color: "#000", // Change the text color to black
  };

  const mainContainerStyle = {
    display: "flex",
    justifyContent: "center",
    alignItems: "flex-start",
    marginTop: "140px", // to avoid header overlap
    padding: "20px",
    flexWrap: "wrap",
  };

  const sidebarStyle = {
    width: "250px",
    backgroundColor: "#fff",
    padding: "20px",
    borderRadius: "8px",
    boxShadow: "0 2px 10px rgba(0, 0, 0, 0.1)",
    margin: "10px",
  };

  const sidebarHeadingStyle = {
    marginBottom: "15px",
    fontSize: "20px",
    color: "#333",
    textAlign: "center",
  };

  const dropdownToggleStyle = {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "10px 15px",
    border: "1px solid #ccc",
    borderRadius: "4px",
    cursor: isUploading ? "not-allowed" : "pointer",
    backgroundColor: "#fff",
    transition: "background-color 0.3s, border-color 0.3s",
  };

  const dropdownStyle = {
    marginTop: "10px",
    backgroundColor: "#fff",
    border: "1px solid #ccc",
    borderRadius: "4px",
    listStyle: "none",
    padding: "0",
    boxShadow: "0 2px 10px rgba(0, 0, 0, 0.1)",
  };

  const dropdownItemStyle = {
    padding: "10px 15px",
    cursor: "pointer",
    borderBottom: "1px solid #eee",
    transition: "background-color 0.2s",
  };

  const contentStyle = {
    flex: 1,
    minWidth: "300px",
    backgroundColor: "#fff",
    padding: "20px",
    borderRadius: "8px",
    boxShadow: "0 2px 10px rgba(0, 0, 0, 0.1)",
    textAlign: "center",
    margin: "10px",
  };

  const contentHeadingStyle = {
    marginBottom: "20px",
    color: "#333",
  };

  const inputStyle = {
    padding: "10px",
    borderRadius: "4px",
    border: "1px solid #ccc",
    marginBottom: "20px",
    cursor: isUploading ? "not-allowed" : "pointer",
  };

  const uploadButtonStyle = {
    padding: "10px 20px",
    backgroundColor: "rgb(226, 27, 27)", // Match the header color
    color: "#fff",
    border: "none",
    borderRadius: "4px",
    cursor: isUploading ? "not-allowed" : "pointer",
    fontSize: "16px",
    transition: "background-color 0.3s",
  };

  const disabledButtonStyle = {
    ...uploadButtonStyle,
    backgroundColor: "#aaa",
  };

  const progressContainerStyle = {
    width: "100%",
    backgroundColor: "#e0e0e0",
    borderRadius: "10px",
    margin: "20px 0",
    overflow: "hidden",
    boxShadow: "inset 0 1px 3px rgba(0, 0, 0, 0.2)",
  };

  const progressBarStyle = {
    height: "20px",
    width: `${progress}%`,
    background: "linear-gradient(90deg, rgb(227, 206, 206), rgb(226, 27, 27))", // Match the header color
    borderRadius: "10px",
    transition: "width 0.4s ease",
    boxShadow: "0 2px 4px rgba(0,0,0,0.2)",
  };

  const progressTextStyle = {
    marginTop: "5px",
    fontSize: "14px",
    fontWeight: "bold",
    color: "#333",
  };

  const errorStyle = {
    marginTop: "20px",
    color: "rgb(226, 27, 27)", // Match the header color
    fontWeight: "bold",
  };

  const fileListContainerStyle = {
    marginTop: "10px",
    textAlign: "left",
    maxHeight: (uploadedFiles?.length || 0) > 5 ? "300px" : "auto",
    overflowY: (uploadedFiles?.length || 0) > 5 ? "scroll" : "visible",
    border: (uploadedFiles?.length || 0) > 5 ? "1px solid #ccc" : "none",
    borderRadius: "8px",
    padding: "10px",
  };

  const fileItemStyle = {
    marginBottom: "10px",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    padding: "10px",
    backgroundColor: "#f9f9f9",
    borderRadius: "4px",
    transition: "background-color 0.3s",
  };

  const downloadButtonStyle = {
    padding: "5px 10px",
    backgroundColor: "rgb(226, 27, 27)", // Match the header color
    color: "#fff",
    border: "none",
    borderRadius: "4px",
    cursor: "pointer",
    transition: "background-color 0.3s",
  };

  // Spinner style (for upload loading indicator)
  const spinnerStyle = {
    border: "4px solid #f3f3f3",
    borderTop: "4px solid rgb(226, 27, 27)", // Match the header color
    borderRadius: "50%",
    width: "30px",
    height: "30px",
    animation: "spin 1s linear infinite",
    margin: "20px auto",
  };

  const convertedFilesHeadingStyle = {
    textAlign: "left", // Align the heading to the left
    marginTop: "20px",
    color: "#333",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
  };

  const downloadAllButtonStyle = {
    padding: "5px 10px",
    backgroundColor: "rgb(226, 27, 27)", // Match the header color
    color: "#fff",
    border: "none",
    borderRadius: "4px",
    cursor: "pointer",
    transition: "background-color 0.3s",
  };

  return (
    <div style={outerContainerStyle}>
      {/* Global styles for animations and hover effects */}
      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
        li:hover { background-color: #f1f1f1; }
        button:hover { background-color: #b22222; } /* Darker shade of the header color */
        a:hover { background-color: #b22222; display: inline-block; } /* Ensure the anchor tag can have a background */
        @keyframes progressBar {
          0% { width: 0; }
          100% { width: ${progress}%; }
        }
      `}</style>
      <header style={headerStyle}>
        <img
          src="/hqls.png" // Replace with your actual image URL or local path (e.g., /logo.png)
          alt="Logo"
          style={logoStyle}
        />
        <span style={headerTextStyle}>HQLS CONVERTER</span>
      </header>
      <div style={mainContainerStyle}>
        <aside style={sidebarStyle}>
          <h3 style={sidebarHeadingStyle}>FILE CONVERTER</h3>
          <div
            onClick={
              !isUploading ? () => setShowDropdown(!showDropdown) : undefined
            }
            style={dropdownToggleStyle}
          >
            <span>{selectedConversion}</span>
            <span>▼</span>
          </div>
          {showDropdown && (
            <ul style={dropdownStyle}>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("DOC-TO-XLSX")}
              >
                DOC-TO-XLSX
              </li>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("PDF-TO-XLSX")}
              >
                PDF-TO-XLSX
              </li>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("HTML-TO-XLSX")}
              >
                HTML-TO-XLSX
              </li>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("JSON-TO-XLSX")}
              >
                JSON-TO-XLSX
              </li>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("PO-TO-XLSX")}
              >
                PO-TO-XLSX
              </li>
              <li
                style={dropdownItemStyle}
                onClick={() => handleDropdownItemClick("XLS-TO-XLSX")}
              >
                XLS-TO-XLSX
              </li>
              <li
                style={{ ...dropdownItemStyle, borderBottom: "none" }}
                onClick={() => handleDropdownItemClick("TMX-TO-XLSX")}
              >
                TMX-TO-XLSX
              </li>
            </ul>
          )}
        </aside>
        <section style={contentStyle}>
          <h2 style={contentHeadingStyle}>File Upload</h2>
          <input
            type="file"
            multiple
            onChange={handleFileChange}
            style={inputStyle}
            disabled={isUploading}
            ref={fileInputRef}
          />
          <br />
          <button
            onClick={uploadFiles}
            disabled={
              files.length === 0 ||
              selectedConversion === "Select Conversion" ||
              isUploading
            }
            style={
              files.length === 0 ||
              selectedConversion === "Select Conversion" ||
              isUploading
                ? disabledButtonStyle
                : uploadButtonStyle
            }
          >
            Upload
          </button>

          {/* Loading spinner */}
          {isUploading && <div style={spinnerStyle}></div>}

          {/* Progress Bar */}
          {progress > 0 && (
            <div style={progressContainerStyle}>
              <div
                style={{
                  ...progressBarStyle,
                  animation: `progressBar 1s ease-out`,
                }}
              ></div>
              <div style={progressTextStyle}>{progress}%</div>
            </div>
          )}

          {errorMessage && <div style={errorStyle}>{errorMessage}</div>}

          {uploadedFiles &&
            uploadedFiles.length > 0 &&
            uploadedFiles.some(
              (file) => file.convertedName && file.convertedUrl
            ) && (
              <>
                <div style={convertedFilesHeadingStyle}>
                  <h3>Converted File(s)</h3>
                  <div style={{ display: "flex", gap: "10px" }}>
                    <button
                      style={{
                        backgroundColor: "#4CAF50", // Green color for "COMPLETED" button
                        color: "#fff",
                        padding: "10px",
                        border: "none",
                        borderRadius: "4px",
                        cursor: "pointer",
                      }}
                      onClick={() => {
                        setFiles([]);
                        setUploadedFiles([]);
                        setSelectedConversion("Select Conversion");
                        setErrorMessage("");
                        setProgress(0);

                        // Clear the file input field
                        if (fileInputRef.current) {
                          fileInputRef.current.value = null;
                        }
                      }}
                    >
                      COMPLETED
                    </button>
                    <button
                      style={downloadAllButtonStyle}
                      onClick={downloadAllFiles}
                    >
                      DOWNLOAD ALL
                    </button>
                  </div>
                </div>
                <div style={fileListContainerStyle}>
                  <ul style={{ padding: 0, listStyle: "none" }}>
                    {uploadedFiles.map((file, index) => (
                      <li key={index} style={fileItemStyle}>
                        <span>{file.convertedName}</span>
                        <a
                          href={file.convertedUrl}
                          download={file.convertedName}
                        >
                          <button style={downloadButtonStyle}>Download</button>
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>
              </>
            )}
        </section>
      </div>
    </div>
  );
};

export default FileUpload;
