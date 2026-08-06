import { Router } from 'express';
import mongoose from 'mongoose';
import Project from '../models/projectModel.js';
import { verifyAdmin } from '../utils/verifyToken.js';
import { runtimeProjects, makeProject } from '../data/runtimeStore.js';

const router = Router();

router.get('/', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    return res.json({ projects: runtimeProjects });
  }

  try {
    const projects = await Project.find().sort({ createdAt: -1 });
    res.json({ projects: projects.length ? projects : runtimeProjects });
  } catch (err) {
    console.error('Project fallback:', err.message);
    res.json({ projects: runtimeProjects });
  }
});

router.get('/:slug', async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const project = runtimeProjects.find((item) => item.slug === req.params.slug);
    if (!project) return res.status(404).json({ message: 'Project not found' });
    return res.json(project);
  }

  try {
    const project = await Project.findOne({ slug: req.params.slug });
    if (!project) return res.status(404).json({ message: 'Project not found' });
    res.json(project);
  } catch (err) {
    res.status(500).json({ message: 'Error fetching project' });
  }
});

router.post('/', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const candidate = makeProject(req.body);
    if (runtimeProjects.some((project) => project.slug === candidate.slug)) {
      return res.status(409).json({ message: 'A project with this slug already exists' });
    }
    const created = { ...candidate, _id: `project-${Date.now()}` };
    runtimeProjects.unshift(created);
    return res.status(201).json(created);
  }

  try {
    const newProject = new Project(req.body);
    const savedProject = await newProject.save();
    res.status(201).json(savedProject);
  } catch (err) {
    res.status(400).json({ message: err.message || 'Error creating project' });
  }
});

router.put('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeProjects.findIndex((project) => project._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Project not found' });
    const candidate = makeProject(req.body, runtimeProjects[index]);
    const duplicate = runtimeProjects.some((project) => project._id !== req.params.id && project.slug === candidate.slug);
    if (duplicate) return res.status(409).json({ message: 'A project with this slug already exists' });
    runtimeProjects[index] = candidate;
    return res.json(runtimeProjects[index]);
  }

  try {
    const updatedProject = await Project.findByIdAndUpdate(
      req.params.id,
      req.body,
      { new: true, runValidators: true }
    );
    if (!updatedProject) return res.status(404).json({ message: 'Project not found' });
    res.json(updatedProject);
  } catch (err) {
    res.status(400).json({ message: err.message || 'Error updating project' });
  }
});

router.delete('/:id', verifyAdmin, async (req, res) => {
  if (mongoose.connection.readyState !== 1) {
    const index = runtimeProjects.findIndex((project) => project._id === req.params.id);
    if (index === -1) return res.status(404).json({ message: 'Project not found' });
    runtimeProjects.splice(index, 1);
    return res.json({ message: 'Project deleted' });
  }

  try {
    const deletedProject = await Project.findByIdAndDelete(req.params.id);
    if (!deletedProject) return res.status(404).json({ message: 'Project not found' });
    res.json({ message: 'Project deleted' });
  } catch (err) {
    res.status(500).json({ message: 'Error deleting project' });
  }
});

export default router;