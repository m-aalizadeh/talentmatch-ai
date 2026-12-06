import {
  BadRequestException,
  Injectable,
  InternalServerErrorException,
  NotFoundException,
} from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { extname } from 'node:path';
import { readFile, unlink } from 'node:fs/promises';
import { validateResumeFile } from './utils/file-validator';
import { StorageService } from '../storage/storage.service';
import { randomUUID } from 'node:crypto';
import { ExtractedSkill, MlService } from './ml.service';

@Injectable()
export class ResumesService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly storage: StorageService,
    private readonly mlService: MlService,
  ) {}

  async upload(file: Express.Multer.File, userId: string) {
    if (!file) {
      throw new BadRequestException('File is Required!');
    }

    let objectKey: string | undefined;
    let objectUploaded = false;
    let resumeId: string | undefined;

    try {
      const detectedMimeType = await validateResumeFile(file.path);
      const fileBuffer = await readFile(file.path);
      const extention = extname(file.originalname).toLowerCase();
      objectKey = `${userId}/${randomUUID()}${extention}`;

      await this.storage.upload(objectKey, fileBuffer, detectedMimeType);

      objectUploaded = true;

      const resume = await this.prisma.resume.create({
        data: {
          fileName: file.originalname,
          objectKey,
          bucket: this.storage.getBucket(),
          mimeType: detectedMimeType,
          fileSize: file.size,
          userId,
          status: 'PROCESSING',
        },
      });

      resumeId = resume.id;
      try {
        const extractionResult = await this.mlService.extractResume(
          fileBuffer,
          file.originalname,
          detectedMimeType,
        );

        await this.saveExtractedSkills(resumeId, extractionResult.skills);
        const processedResume = await this.prisma.resume.update({
          where: { id: resumeId },
          data: {
            rawText: extractionResult.raw_text,
            cleanedText: extractionResult.cleaned_text,
            characterCount: extractionResult.character_count,
            status: 'PROCESSED',
          },
        });
        return {
          message: 'Resume uploaded successfully!',
          processedResume,
        };
      } catch (error) {
        await this.prisma.resume.update({
          where: { id: resumeId },
          data: { status: 'FAILED' },
        });
        throw error;
      }
    } catch (error) {
      if (objectUploaded && objectKey && !resumeId) {
        await this.storage.delete(objectKey).catch(() => undefined);
      }

      throw error;
    } finally {
      await unlink(file.path).catch(() => undefined);
    }
  }

  async getDownloadUrl(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found');
    }

    const downloadUrl = await this.storage.getDownloadUrl(
      resume.objectKey,
      300,
    );

    return {
      downloadUrl,
      expiresIn: 300,
    };
  }

  async delete(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found');
    }

    const isDeleted = await this.storage.delete(resume.objectKey);

    if (!isDeleted) {
      throw new InternalServerErrorException(
        'Could not delete resume from storage',
      );
    }

    await this.prisma.resume.delete({
      where: { id: resume.id },
    });
    return {
      message: 'Resume deleted successfully!',
    };
  }

  async getAll(userId: string, page = 1, limit = 10) {
    const skip = (page - 1) * 10;

    const [resumes, total] = await this.prisma.$transaction([
      this.prisma.resume.findMany({
        where: { userId },
        select: {
          id: true,
          fileName: true,
          mimeType: true,
          fileSize: true,
          status: true,
          createdAt: true,
        },
        orderBy: {
          createdAt: 'desc',
        },
        skip,
        take: limit,
      }),
      this.prisma.resume.count({ where: { userId } }),
    ]);

    return {
      data: resumes,
      meta: {
        total,
        page,
        limit,
        totalPages: Math.ceil(total / limit),
      },
    };
  }

  async retry(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found!');
    }

    if (resume.status !== 'FAILED') {
      throw new BadRequestException('Only failed resumes can be retried!');
    }

    await this.prisma.resume.update({
      where: { id: resumeId },
      data: {
        status: 'PROCESSING',
      },
    });

    try {
      const fileBuffer = await this.storage.download(resume.objectKey);

      const extractionResult = await this.mlService.extractResume(
        fileBuffer,
        resume.fileName,
        resume.mimeType,
      );

      await this.saveExtractedSkills(resumeId, extractionResult.skills);

      const processedResume = await this.prisma.resume.update({
        where: { id: resume.id },
        data: {
          rawText: extractionResult.raw_text,
          cleanedText: extractionResult.cleaned_text,
          characterCount: extractionResult.character_count,
          status: 'PROCESSED',
        },
      });

      return {
        message: 'Resume processed successfully!',
        resume: processedResume,
      };
    } catch (error) {
      await this.prisma.resume.update({
        where: { id: resumeId },
        data: {
          status: 'FAILED',
        },
      });

      throw error;
    }
  }

  private async saveExtractedSkills(
    resumeId: string,
    skills: { name: string; category: string }[],
  ) {
    const uniqueSkills = [
      ...new Map(skills.map((skill) => [skill.name, skill])).values(),
    ];

    await this.prisma.$transaction(async (tx) => {
      // 1. Remove previous associations
      await tx.resumeSkill.deleteMany({
        where: { resumeId },
      });

      if (uniqueSkills.length === 0) return;

      // 2. Create missing skills
      await tx.skill.createMany({
        data: uniqueSkills.map((skill) => ({
          name: skill.name,
          category: skill.category,
        })),
        skipDuplicates: true,
      });

      // 3. Group skills by category
      const skillsByCategory = new Map<string, string[]>();

      for (const skill of uniqueSkills) {
        const names = skillsByCategory.get(skill.category) ?? [];
        names.push(skill.name);
        skillsByCategory.set(skill.category, names);
      }

      // 4. Update categories without await inside the loop
      const categoryUpdates = Array.from(skillsByCategory.entries()).map(
        ([category, names]) =>
          tx.skill.updateMany({
            where: {
              name: { in: names },
            },
            data: { category },
          }),
      );

      await Promise.all(categoryUpdates);

      // 5. Fetch skill IDs
      const savedSkills = await tx.skill.findMany({
        where: {
          name: {
            in: uniqueSkills.map((skill) => skill.name),
          },
        },
        select: {
          id: true,
        },
      });

      // 6. Create all resume-skill relations
      await tx.resumeSkill.createMany({
        data: savedSkills.map((skill) => ({
          resumeId,
          skillId: skill.id,
        })),
        skipDuplicates: true,
      });
    });
  }
}
