import CommonForm from "@/common/CommonForm";
import { addProductFormElements } from "@/config";
import {
  addNewProduct,
  fetchAllAdminProducts,
  updateProduct,
  uploadImageToCloudinary,
} from "@/store/AdminProductSlice";
import { Button, Dialog, DialogContent, Typography } from "@mui/material";
import React, { useState } from "react";
import { useDispatch } from "react-redux";
import { toast } from "sonner";


function SaveProduct({
  formData,
  setFormData,
  currentEditedId,
  setCurrentEditedId,
  imageFile,
  onClose,
  imageLoading,
  setShow3dUploader
}) {
  const dispatch = useDispatch();
  const isFormValid = () => {
    const result = Object.values(formData).every(
      (value) =>
        value !== null && value !== undefined && String(value).trim() !== "",
    );

    return result;
  };



  const handleOpen3dForm = () => {
    setShow3dUploader(true);
  };

  const handleUpdateSubmit = async (e) => {
    e.preventDefault();

    try {
      let imageUrl = formData.image;
      if (imageFile) {
        const uploadResult = await dispatch(
          uploadImageToCloudinary(imageFile),
        ).unwrap();
        imageUrl = uploadResult.imageUrl;
      }

      const updatedData = {
        ...formData,
        imageUrl: imageUrl,
      };

      const result = await dispatch(
        updateProduct({
          id: currentEditedId,
          formData: updatedData,
        }),
      ).unwrap();
      if (result?.message) {
        toast.success(result.message);
      }
      await dispatch(fetchAllAdminProducts()).unwrap();
      onClose();
    } catch (error) {
      toast.error(error?.message);
    }
  };

  if (imageLoading) return;

  return (
    <>
      <CommonForm
        formData={formData}
        formControls={addProductFormElements}
        setFormData={setFormData}
        onClick={handleOpen3dForm}
        onSubmit={handleUpdateSubmit}
        button3dGen={`${currentEditedId == null ? "continue to 3d generation" : "update"}`}
        isBtnDisabled={!isFormValid()}
      />

    </>
  );
}

export default SaveProduct;