import React, { useState, useRef, useEffect } from "react";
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
  const [targetProgress, setTargetProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);

  const CONVERSION_TYPES = [
    "DOC-TO-XLSX",
    "PDF-TO-XLSX",
    "HTML-TO-XLSX",
    "JSON-TO-XLSX",
    "PO-TO-XLSX",
    "XLS-TO-XLSX",
    "TMX-TO-XLSX",
    "XLSX-TO-JSON",
  ];

  const supportedFileTypes = {
    "DOC-TO-XLSX": [".doc", ".docx"],
    "PDF-TO-XLSX": [".pdf"],
    "HTML-TO-XLSX": [".html", ".htm"],
    "JSON-TO-XLSX": [".json"],
    "PO-TO-XLSX": [".po"],
    "XLS-TO-XLSX": [".xls"],
    "TMX-TO-XLSX": [".tmx"],
    "XLSX-TO-JSON": [".xlsx"],
  };

  // Define a mapping of conversion types to output file extensions
  const outputFileExtensions = {
    "DOC-TO-XLSX": ".xlsx",
    "PDF-TO-XLSX": ".xlsx",
    "HTML-TO-XLSX": ".xlsx",
    "JSON-TO-XLSX": ".xlsx",
    "PO-TO-XLSX": ".xlsx",
    "XLS-TO-XLSX": ".xlsx",
    "TMX-TO-XLSX": ".xlsx",
    "XLSX-TO-JSON": ".json",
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

  // Update pollJobStatus to use setTargetProgress
  const pollJobStatus = async (jobIds, initialFiles, setTargetProgress) => {
    const interval = 5000; // Poll every 5 seconds for more dynamic updates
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

        // Conversion phase: 70-99%
        const completed = statuses.filter(
          (status) => status.status === "SUCCESS" || status.status === "FAILURE"
        ).length;
        const total = statuses.length;
        const conversionProgress = total
          ? Math.round(70 + (completed / total) * 29) // 70-99%
          : 70;
        setTargetProgress(conversionProgress);

        // Check if all jobs are completed
        const allCompleted = statuses.every(
          (status) => status.status === "SUCCESS" || status.status === "FAILURE"
        );

        if (allCompleted || Date.now() - startTime > timeout) {
          setTargetProgress(100);
          clearInterval(pollingInterval); // Stop polling

          if (allCompleted) {
            const convertedFiles = statuses
              .filter((status) => status.status === "SUCCESS" && status.result)
              .flatMap((status) =>
                (status.result || []).map((file) => ({
                  convertedName: file.filename,
                  convertedUrl: file.s3_url, // Use S3 URL
                }))
              );

            console.log("Files before merging (passed-in):", filesForMerging);
            console.log("Converted files:", convertedFiles);

            // Merge files by matching filenames
            const mergedFiles = filesForMerging.map((file) => {
              // Get the expected output file extension based on the selected conversion type
              const outputExtension =
                outputFileExtensions[selectedConversion] || "";

              // Replace the input file extension with the expected output file extension
              const expectedConvertedName = file.filename.replace(
                /\.[^/.]+$/,
                outputExtension
              );

              // Find the converted file in the convertedFiles array
              const convertedFile = convertedFiles.find(
                (converted) => converted.convertedName === expectedConvertedName
              );

              return {
                filename: file.filename,
                s3_url: file.s3_url,
                convertedName: convertedFile?.convertedName,
                convertedUrl: convertedFile?.convertedUrl,
              };
            });

            // Update state with merged files
            setUploadedFiles(mergedFiles);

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

            console.log("Final merged files:", mergedFiles);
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

  const handleDropdownItemClick = (conversionType) => {
    setSelectedConversion(conversionType);
    setShowDropdown(false);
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
      setErrorMessage(
        `Please upload files with the following extensions: ${validExtensions.join(
          ", "
        )}.`
      );
      return;
    }

    if (selectedFiles.length > 50) {
      setErrorMessage("You can only upload up to 50 files at a time.");
      setFiles([]);
      if (fileInputRef.current) {
        fileInputRef.current.value = null;
      }
      return;
    }

    setErrorMessage("");
    setFiles(selectedFiles);
  };

  const uploadFiles = async () => {
    setProgress(1); // Start at 1%
    setTargetProgress(1);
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
          timeout: 600000,
          onUploadProgress: (progressEvent) => {
            // Upload phase: 1-70%
            const percentCompleted = Math.round(
              1 + (progressEvent.loaded / progressEvent.total) * 69
            );
            setTargetProgress(percentCompleted);
          },
        }
      );

      const jobIds = response.data.job_id ? [response.data.job_id] : [];
      console.log("Job IDs:", jobIds);
      const fileBatch = (response.data.file_batch || []).map((file) => ({
        filename: file.filename,
        s3_url: file.s3_url,
      }));
      console.log("File batch:", fileBatch);

      setUploadedFiles(fileBatch);

      if (jobIds.length > 0) {
        pollJobStatus(jobIds, fileBatch, setTargetProgress);
      }
    } catch (error) {
      console.error("Upload failed:", error);
      setErrorMessage("Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
    }
  };

  const downloadAllFiles = async () => {
    const zip = new JSZip();
    const folder = zip.folder("converted_files");

    try {
      for (const file of uploadedFiles) {
        try {
          if (!file.convertedName || !file.convertedUrl) {
            console.error(`Invalid file: ${JSON.stringify(file)}`);
            continue;
          }

          const response = await axios.get(file.convertedUrl, {
            responseType: "blob",
          });

          folder.file(file.convertedName, response.data);
        } catch (error) {
          console.error(
            `Failed to download file: ${file.convertedName}`,
            error
          );
        }
      }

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
    display: "flex",
    justifyContent: "space-between",
    alignItems: "flex-start", // align button to top
    flexWrap: "wrap", // allow filename to wrap
    padding: "10px",
    marginBottom: "8px",
    backgroundColor: "#f9f9f9",
    borderRadius: "4px",
  };

  const fileNameStyle = {
    flex: "1 1 0%",
    minWidth: 0, // allow shrinking
    whiteSpace: "normal", // enable wrapping
    overflowWrap: "break-word",
    wordBreak: "break-word",
    marginRight: "12px",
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

  // Animate progress bar smoothly toward targetProgress
  useEffect(() => {
    if (progress < targetProgress) {
      const timer = setInterval(() => {
        setProgress((prev) => {
          // Use a smaller increment for extra smoothness
          const next = prev + 1;
          if (next >= targetProgress) {
            clearInterval(timer);
            return targetProgress;
          }
          return next;
        });
      }, 10); // Faster animation for smoother effect
      return () => clearInterval(timer);
    }
    if (progress > targetProgress) {
      setProgress(targetProgress);
    }
  }, [targetProgress, progress]);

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
              {CONVERSION_TYPES.map((type) => (
                <li
                  key={type}
                  style={dropdownItemStyle}
                  onClick={() => handleDropdownItemClick(type)}
                >
                  {type}
                </li>
              ))}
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
            disabled={isUploading || selectedConversion === "Select Conversion"}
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
                  <ul style={{ listStyle: "none", padding: 0 }}>
                    {uploadedFiles.map((file, idx) => (
                      <li key={idx} style={fileItemStyle}>
                        <span style={fileNameStyle}>{file.convertedName}</span>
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
